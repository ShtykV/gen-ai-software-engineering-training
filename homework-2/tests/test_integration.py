"""End-to-end integration and concurrency tests for the Intelligent Customer Support System."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

DEMO_DIR = Path(__file__).resolve().parent.parent / "demo"


def _make_ticket_payload(idx: int = 1, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "customer_id": f"CUST-INT-{idx:03d}",
        "customer_email": f"user{idx}@example.com",
        "customer_name": f"Integration User {idx}",
        "subject": f"Cannot login - critical 2FA error #{idx}",
        "description": (
            f"Ticket #{idx}: After resetting my password I cannot access my account "
            "and 2FA authentication keeps failing in production."
        ),
        "tags": ["integration", "auth"],
        "metadata": {
            "source": "web_form",
            "browser": "Chrome 131",
            "device_type": "desktop",
        },
    }
    payload.update(overrides)
    return payload


def test_complete_ticket_lifecycle(client: TestClient) -> None:
    """Verify full lifecycle: create -> get -> auto-classify -> override -> resolve -> reopen -> delete -> 404."""
    # 1. Create ticket without auto-classification
    create_resp = client.post("/tickets", json=_make_ticket_payload(1))
    assert create_resp.status_code == 201
    created = create_resp.json()
    ticket_id = created["id"]
    assert created["category"] == "other"
    assert created["priority"] == "medium"
    assert created["status"] == "new"
    assert created["resolved_at"] is None
    assert created["classification_overridden"] is False

    # 2. Retrieve created ticket
    get_resp = client.get(f"/tickets/{ticket_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == ticket_id

    # 3. Auto-classify via dedicated endpoint
    classify_resp = client.post(f"/tickets/{ticket_id}/auto-classify")
    assert classify_resp.status_code == 200
    cls_body = classify_resp.json()
    assert cls_body["ticket_id"] == ticket_id
    assert cls_body["category"] == "account_access"
    assert cls_body["priority"] == "urgent"
    assert 0.30 <= cls_body["confidence"] <= 0.99
    assert cls_body["reasoning"]
    assert len(cls_body["keywords_found"]) >= 1

    after_classify = client.get(f"/tickets/{ticket_id}").json()
    assert after_classify["category"] == "account_access"
    assert after_classify["priority"] == "urgent"
    assert after_classify["classification_overridden"] is False

    # 4. Manual override of category and priority
    override_resp = client.put(
        f"/tickets/{ticket_id}",
        json={"category": "technical_issue", "priority": "high", "assigned_to": "agent-42"},
    )
    assert override_resp.status_code == 200
    overridden = override_resp.json()
    assert overridden["category"] == "technical_issue"
    assert overridden["priority"] == "high"
    assert overridden["assigned_to"] == "agent-42"
    assert overridden["classification_overridden"] is True

    # 5. Resolve ticket -> sets resolved_at
    resolve_resp = client.put(f"/tickets/{ticket_id}", json={"status": "resolved"})
    assert resolve_resp.status_code == 200
    resolved = resolve_resp.json()
    assert resolved["status"] == "resolved"
    assert resolved["resolved_at"] is not None

    # 6. Reopen ticket -> clears resolved_at
    reopen_resp = client.put(f"/tickets/{ticket_id}", json={"status": "in_progress"})
    assert reopen_resp.status_code == 200
    reopened = reopen_resp.json()
    assert reopened["status"] == "in_progress"
    assert reopened["resolved_at"] is None

    # 7. Delete ticket -> 204, subsequent GET -> 404
    delete_resp = client.delete(f"/tickets/{ticket_id}")
    assert delete_resp.status_code == 204
    assert client.get(f"/tickets/{ticket_id}").status_code == 404


def test_bulk_import_with_auto_classification(app: FastAPI, client: TestClient) -> None:
    """Import 50 CSV tickets with auto_classify=true and verify every ticket has classification data."""
    csv_bytes = (DEMO_DIR / "sample_tickets.csv").read_bytes()
    resp = client.post(
        "/tickets/import?auto_classify=true",
        files={"file": ("sample_tickets.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 200
    summary = resp.json()
    assert summary["total"] == 50
    assert summary["successful"] == 50
    assert summary["failed"] == 0
    assert len(summary["imported_ids"]) == 50
    assert summary["errors"] == []

    list_resp = client.get("/tickets?limit=100")
    assert list_resp.status_code == 200
    listing = list_resp.json()
    assert listing["total"] == 50
    assert len(listing["items"]) == 50

    for item in listing["items"]:
        assert item["classification_confidence"] is not None
        assert 0.30 <= item["classification_confidence"] <= 0.99
        assert item["classification_reasoning"]
        assert item["classification_overridden"] is False

    # Confirm classification audit log persisted for imported tickets
    first_id = summary["imported_ids"][0]
    logs = app.state.repo.get_classification_logs(first_id)
    assert len(logs) == 1
    assert logs[0]["triggered_by"] == "bulk_import"


def test_concurrent_operations_25_simultaneous_requests(client: TestClient) -> None:
    """Run 25+ concurrent create/list/classify/update operations against WAL SQLite with zero lock errors."""
    seed_ids: list[str] = []
    for i in range(5):
        r = client.post("/tickets", json=_make_ticket_payload(i + 100))
        assert r.status_code == 201
        seed_ids.append(r.json()["id"])

    def _worker(worker_id: int) -> tuple[str, int]:
        op_type = worker_id % 4
        if op_type == 0:
            r = client.post(
                "/tickets?auto_classify=true",
                json=_make_ticket_payload(worker_id + 1),
            )
            return ("create", r.status_code)
        if op_type == 1:
            r = client.get("/tickets?limit=50")
            return ("list", r.status_code)
        if op_type == 2:
            target_id = seed_ids[worker_id % len(seed_ids)]
            r = client.post(f"/tickets/{target_id}/auto-classify")
            return ("classify", r.status_code)
        target_id = seed_ids[worker_id % len(seed_ids)]
        r = client.put(
            f"/tickets/{target_id}",
            json={"assigned_to": f"agent-{worker_id}"},
        )
        return ("update", r.status_code)

    total_workers = 28
    results: list[tuple[str, int]] = []
    with ThreadPoolExecutor(max_workers=25) as executor:
        futures = [executor.submit(_worker, i) for i in range(total_workers)]
        for future in as_completed(futures):
            results.append(future.result())

    assert len(results) == total_workers
    expected_codes = {"create": 201, "list": 200, "classify": 200, "update": 200}
    for op, code in results:
        assert code == expected_codes[op], f"Unexpected status {code} for {op}"

    created_count = sum(1 for op, _ in results if op == "create")
    final_list = client.get("/tickets?limit=100").json()
    assert final_list["total"] == len(seed_ids) + created_count


def test_combined_filtering_category_priority_status(client: TestClient) -> None:
    """Import JSON (20) + XML (30) datasets and verify combined category + priority + status + search filtering."""
    json_bytes = (DEMO_DIR / "sample_tickets.json").read_bytes()
    xml_bytes = (DEMO_DIR / "sample_tickets.xml").read_bytes()

    r_json = client.post(
        "/tickets/import",
        files={"file": ("sample_tickets.json", json_bytes, "application/json")},
    )
    assert r_json.status_code == 200
    assert r_json.json()["successful"] == 20

    r_xml = client.post(
        "/tickets/import",
        files={"file": ("sample_tickets.xml", xml_bytes, "application/xml")},
    )
    assert r_xml.status_code == 200
    assert r_xml.json()["successful"] == 30

    all_tickets = client.get("/tickets?limit=100").json()
    assert all_tickets["total"] == 50

    # Pick a concrete ticket from the imported set to test exact combined filters
    sample = all_tickets["items"][0]
    search_token = sample["subject"].split()[0]

    filtered_resp = client.get(
        "/tickets",
        params={
            "category": sample["category"],
            "priority": sample["priority"],
            "status": sample["status"],
            "search": search_token,
        },
    )
    assert filtered_resp.status_code == 200
    filtered = filtered_resp.json()
    assert filtered["total"] >= 1
    assert any(item["id"] == sample["id"] for item in filtered["items"])

    for item in filtered["items"]:
        assert item["category"] == sample["category"]
        assert item["priority"] == sample["priority"]
        assert item["status"] == sample["status"]
        combined_text = f"{item['subject']} {item['description']} {item['customer_name']} {item['customer_email']}".lower()
        assert search_token.lower() in combined_text


def test_delete_ticket_cascades_classification_logs(app: FastAPI, client: TestClient) -> None:
    """Verify classification_logs rows are created on classify and cascade-deleted with the parent ticket."""
    create_resp = client.post(
        "/tickets?auto_classify=true",
        json=_make_ticket_payload(77),
    )
    assert create_resp.status_code == 201
    ticket_id = create_resp.json()["id"]

    # Trigger a second classification via endpoint
    reclassify_resp = client.post(f"/tickets/{ticket_id}/auto-classify")
    assert reclassify_resp.status_code == 200

    logs_before = app.state.repo.get_classification_logs(ticket_id)
    assert len(logs_before) == 2
    assert {entry["triggered_by"] for entry in logs_before} == {
        "auto_on_create",
        "manual_endpoint",
    }

    # Delete ticket and confirm ON DELETE CASCADE removed all classification_logs
    delete_resp = client.delete(f"/tickets/{ticket_id}")
    assert delete_resp.status_code == 204

    logs_after = app.state.repo.get_classification_logs(ticket_id)
    assert logs_after == []
