"""REST API endpoint tests for the Intelligent Customer Support System."""

from pathlib import Path

from fastapi.testclient import TestClient

DEMO_DIR = Path(__file__).resolve().parent.parent / "demo"


def _sample_ticket_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "customer_id": "CUST-401",
        "customer_email": "alice.smith@example.com",
        "customer_name": "Alice Smith",
        "subject": "Cannot login after password reset",
        "description": (
            "I tried to reset my password twice and my 2FA code keeps failing. "
            "I cannot access my account."
        ),
        "tags": ["auth", "2fa"],
        "metadata": {
            "source": "web_form",
            "browser": "Chrome 131",
            "device_type": "desktop",
        },
    }
    payload.update(overrides)
    return payload


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_create_ticket_success(client: TestClient) -> None:
    response = client.post("/tickets", json=_sample_ticket_payload())
    assert response.status_code == 201
    data = response.json()
    assert data["id"]
    assert data["customer_id"] == "CUST-401"
    assert data["customer_email"] == "alice.smith@example.com"
    assert data["category"] == "other"
    assert data["priority"] == "medium"
    assert data["status"] == "new"
    assert data["created_at"]
    assert data["updated_at"]
    assert data["resolved_at"] is None
    assert data["classification_overridden"] is False


def test_create_ticket_with_auto_classify(client: TestClient) -> None:
    response = client.post(
        "/tickets?auto_classify=true",
        json=_sample_ticket_payload(),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["category"] == "account_access"
    assert data["priority"] == "urgent"
    assert 0.30 <= data["classification_confidence"] <= 0.99
    assert data["classification_reasoning"]
    assert len(data["classification_keywords"]) >= 1
    assert data["classification_overridden"] is False


def test_create_ticket_validation_error_returns_400(client: TestClient) -> None:
    bad_payload = _sample_ticket_payload(
        customer_email="not-an-email",
        subject="   ",
        description="short",
    )
    response = client.post("/tickets", json=bad_payload)
    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "Validation Error"
    assert isinstance(body["details"], list)
    assert len(body["details"]) >= 3


def test_get_ticket_by_id_success(client: TestClient) -> None:
    created = client.post("/tickets", json=_sample_ticket_payload()).json()
    response = client.get(f"/tickets/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert response.json()["subject"] == created["subject"]


def test_get_ticket_not_found_returns_404(client: TestClient) -> None:
    response = client.get("/tickets/non-existent-id-123")
    assert response.status_code == 404


def test_list_tickets_and_filters(client: TestClient) -> None:
    client.post(
        "/tickets",
        json=_sample_ticket_payload(
            customer_id="CUST-1",
            subject="Double charge on invoice",
            description="My credit card was charged twice for the same monthly subscription.",
            category="billing_question",
            priority="high",
            status="new",
            assigned_to="agent_anna",
        ),
    )
    client.post(
        "/tickets",
        json=_sample_ticket_payload(
            customer_id="CUST-2",
            subject="Add dark mode to dashboard",
            description="Feature request: please add a dark mode theme option for night work.",
            category="feature_request",
            priority="low",
            status="in_progress",
            assigned_to="agent_bob",
        ),
    )

    all_resp = client.get("/tickets")
    assert all_resp.status_code == 200
    assert all_resp.json()["total"] == 2
    assert len(all_resp.json()["items"]) == 2

    filtered = client.get(
        "/tickets",
        params={
            "category": "billing_question",
            "priority": "high",
            "status": "new",
            "search": "invoice",
        },
    )
    assert filtered.status_code == 200
    body = filtered.json()
    assert body["total"] == 1
    assert body["items"][0]["customer_id"] == "CUST-1"

    by_assignee = client.get("/tickets", params={"assigned_to": "agent_bob"})
    assert by_assignee.status_code == 200
    assert by_assignee.json()["total"] == 1
    assert by_assignee.json()["items"][0]["customer_id"] == "CUST-2"


def test_update_ticket_success_and_manual_override(client: TestClient) -> None:
    created = client.post(
        "/tickets?auto_classify=true",
        json=_sample_ticket_payload(),
    ).json()
    ticket_id = created["id"]
    assert created["classification_overridden"] is False
    assert created["resolved_at"] is None

    # Manual category override + resolve sets classification_overridden and resolved_at
    resolved_resp = client.put(
        f"/tickets/{ticket_id}",
        json={
            "category": "technical_issue",
            "status": "resolved",
            "assigned_to": "agent_maria",
        },
    )
    assert resolved_resp.status_code == 200
    resolved_data = resolved_resp.json()
    assert resolved_data["category"] == "technical_issue"
    assert resolved_data["status"] == "resolved"
    assert resolved_data["assigned_to"] == "agent_maria"
    assert resolved_data["classification_overridden"] is True
    assert resolved_data["resolved_at"] is not None

    # Reopening clears resolved_at
    reopened_resp = client.put(
        f"/tickets/{ticket_id}",
        json={"status": "in_progress"},
    )
    assert reopened_resp.status_code == 200
    reopened_data = reopened_resp.json()
    assert reopened_data["status"] == "in_progress"
    assert reopened_data["resolved_at"] is None
    assert reopened_data["classification_overridden"] is True


def test_update_ticket_not_found_returns_404(client: TestClient) -> None:
    response = client.put(
        "/tickets/missing-ticket-id",
        json={"priority": "high"},
    )
    assert response.status_code == 404


def test_delete_ticket_success_and_not_found(client: TestClient) -> None:
    created = client.post("/tickets", json=_sample_ticket_payload()).json()
    ticket_id = created["id"]

    delete_resp = client.delete(f"/tickets/{ticket_id}")
    assert delete_resp.status_code == 204

    second_delete = client.delete(f"/tickets/{ticket_id}")
    assert second_delete.status_code == 404

    get_after_delete = client.get(f"/tickets/{ticket_id}")
    assert get_after_delete.status_code == 404


def test_auto_classify_endpoint_success_and_resets_override(client: TestClient) -> None:
    created = client.post("/tickets", json=_sample_ticket_payload()).json()
    ticket_id = created["id"]

    # Manually override first
    overridden = client.put(
        f"/tickets/{ticket_id}",
        json={"category": "billing_question", "priority": "low"},
    ).json()
    assert overridden["classification_overridden"] is True

    # Run auto-classify endpoint -> recomputes and resets classification_overridden=False
    classify_resp = client.post(f"/tickets/{ticket_id}/auto-classify")
    assert classify_resp.status_code == 200
    result = classify_resp.json()
    assert result["ticket_id"] == ticket_id
    assert result["category"] == "account_access"
    assert result["priority"] == "urgent"
    assert 0.30 <= result["confidence"] <= 0.99
    assert result["reasoning"]
    assert len(result["keywords_found"]) >= 1

    refreshed = client.get(f"/tickets/{ticket_id}").json()
    assert refreshed["category"] == "account_access"
    assert refreshed["priority"] == "urgent"
    assert refreshed["classification_overridden"] is False


def test_auto_classify_respects_force_false_when_overridden(client: TestClient) -> None:
    created = client.post("/tickets", json=_sample_ticket_payload()).json()
    ticket_id = created["id"]
    client.put(
        f"/tickets/{ticket_id}",
        json={"category": "billing_question", "priority": "low"},
    )

    resp = client.post(f"/tickets/{ticket_id}/auto-classify?force=false")
    assert resp.status_code == 200
    result = resp.json()
    assert result["category"] == "billing_question"
    assert result["priority"] == "low"

    refreshed = client.get(f"/tickets/{ticket_id}").json()
    assert refreshed["classification_overridden"] is True


def test_auto_classify_not_found_returns_404(client: TestClient) -> None:
    response = client.post("/tickets/does-not-exist/auto-classify")
    assert response.status_code == 404


def test_bulk_import_endpoint_csv_json_xml_and_malformed_400(client: TestClient) -> None:
    # CSV multipart upload with auto_classify=true
    csv_bytes = (DEMO_DIR / "sample_tickets.csv").read_bytes()
    csv_resp = client.post(
        "/tickets/import?auto_classify=true",
        files={"file": ("sample_tickets.csv", csv_bytes, "text/csv")},
    )
    assert csv_resp.status_code == 200
    csv_summary = csv_resp.json()
    assert csv_summary["total"] == 50
    assert csv_summary["successful"] == 50
    assert csv_summary["failed"] == 0
    assert len(csv_summary["imported_ids"]) == 50

    # JSON multipart upload
    json_bytes = (DEMO_DIR / "sample_tickets.json").read_bytes()
    json_resp = client.post(
        "/tickets/import",
        files={"file": ("sample_tickets.json", json_bytes, "application/json")},
    )
    assert json_resp.status_code == 200
    assert json_resp.json()["successful"] == 20

    # XML multipart upload
    xml_bytes = (DEMO_DIR / "sample_tickets.xml").read_bytes()
    xml_resp = client.post(
        "/tickets/import",
        files={"file": ("sample_tickets.xml", xml_bytes, "application/xml")},
    )
    assert xml_resp.status_code == 200
    assert xml_resp.json()["successful"] == 30

    # Partial failure CSV returns 200 with error details
    invalid_csv_bytes = (DEMO_DIR / "invalid_tickets.csv").read_bytes()
    partial_resp = client.post(
        "/tickets/import",
        files={"file": ("invalid_tickets.csv", invalid_csv_bytes, "text/csv")},
    )
    assert partial_resp.status_code == 200
    partial_summary = partial_resp.json()
    assert partial_summary["failed"] >= 1
    assert len(partial_summary["errors"]) >= 1

    # Malformed XML returns 400
    malformed_resp = client.post(
        "/tickets/import",
        files={"file": ("broken.xml", b"<tickets><ticket>", "application/xml")},
    )
    assert malformed_resp.status_code == 400

    # Unsupported file extension returns 400
    unsupported_resp = client.post(
        "/tickets/import",
        files={"file": ("tickets.txt", b"hello world", "text/plain")},
    )
    assert unsupported_resp.status_code == 400


def test_bulk_import_raw_body_json(client: TestClient) -> None:
    raw_json = (DEMO_DIR / "sample_tickets.json").read_bytes()
    resp = client.post(
        "/tickets/import?format=json",
        content=raw_json,
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 200
    assert resp.json()["successful"] == 20
