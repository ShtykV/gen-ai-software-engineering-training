"""Performance benchmark tests for the Intelligent Customer Support System."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import time
from typing import Any

from fastapi.testclient import TestClient

from src.services.classifier import TicketClassifier

DEMO_DIR = Path(__file__).resolve().parent.parent / "demo"


def _perf_payload(idx: int) -> dict[str, Any]:
    return {
        "customer_id": f"CUST-PERF-{idx:04d}",
        "customer_email": f"perf{idx}@example.com",
        "customer_name": f"Perf User {idx}",
        "subject": f"Billing invoice double charge #{idx}",
        "description": (
            f"Performance test ticket #{idx}: I was charged twice on my monthly "
            "invoice and need an urgent refund for the duplicate payment."
        ),
        "tags": ["perf", "billing"],
        "metadata": {
            "source": "api",
            "browser": "httpx",
            "device_type": "desktop",
        },
    }


def test_perf_single_ticket_create(client: TestClient) -> None:
    """Average single ticket creation latency must be < 50ms."""
    iterations = 20
    start = time.perf_counter()
    for i in range(iterations):
        resp = client.post("/tickets", json=_perf_payload(i))
        assert resp.status_code == 201
    elapsed = time.perf_counter() - start
    avg_ms = (elapsed / iterations) * 1000.0
    print(f"\n[PERF] Single ticket create avg: {avg_ms:.2f} ms ({iterations} runs)")
    assert avg_ms < 50.0, f"Expected avg < 50ms, got {avg_ms:.2f}ms"


def test_perf_bulk_import_50_csv_tickets(client: TestClient) -> None:
    """Bulk importing 50 CSV tickets with auto-classification must complete in < 2.0s."""
    csv_bytes = (DEMO_DIR / "sample_tickets.csv").read_bytes()
    start = time.perf_counter()
    resp = client.post(
        "/tickets/import?auto_classify=true",
        files={"file": ("sample_tickets.csv", csv_bytes, "text/csv")},
    )
    elapsed = time.perf_counter() - start
    assert resp.status_code == 200
    summary = resp.json()
    assert summary["successful"] == 50
    assert summary["failed"] == 0
    print(f"\n[PERF] Bulk import 50 CSV tickets (auto_classify=true): {elapsed * 1000:.2f} ms")
    assert elapsed < 2.0, f"Expected < 2.0s, got {elapsed:.3f}s"


def test_perf_list_and_filter_100_tickets(client: TestClient) -> None:
    """Filtered listing over 100 imported tickets (CSV+JSON+XML) must complete in < 100ms."""
    datasets = [
        ("sample_tickets.csv", "text/csv", 50),
        ("sample_tickets.json", "application/json", 20),
        ("sample_tickets.xml", "application/xml", 30),
    ]
    for filename, mime, expected_count in datasets:
        resp = client.post(
            "/tickets/import?auto_classify=true",
            files={"file": (filename, (DEMO_DIR / filename).read_bytes(), mime)},
        )
        assert resp.status_code == 200
        assert resp.json()["successful"] == expected_count

    total_resp = client.get("/tickets?limit=150")
    assert total_resp.status_code == 200
    assert total_resp.json()["total"] == 100

    start = time.perf_counter()
    filtered_resp = client.get(
        "/tickets",
        params={"category": "technical_issue", "priority": "high", "limit": 50},
    )
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    assert filtered_resp.status_code == 200
    print(f"\n[PERF] List & filter across 100 tickets: {elapsed_ms:.2f} ms")
    assert elapsed_ms < 100.0, f"Expected < 100ms, got {elapsed_ms:.2f}ms"


def test_perf_auto_classify_throughput() -> None:
    """Rule-based classifier must classify 100 tickets in < 500ms."""
    classifier = TicketClassifier()
    samples = [
        ("Cannot login to portal", "My 2FA token and password reset fail; cannot access account."),
        ("Production server crash 500", "API timeout error in production down critical outage."),
        ("Duplicate invoice charge", "Please refund the double billing charge on my subscription."),
        ("Feature request dark mode", "Please add a dark mode enhancement suggestion."),
        ("Bug report broken export", "Steps to reproduce: click export, actual crash vs expected CSV."),
    ]
    start = time.perf_counter()
    for i in range(100):
        subject, description = samples[i % len(samples)]
        result = classifier.classify(subject=subject, description=description, ticket_id=f"T-{i}")
        assert 0.30 <= result.confidence <= 0.99
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    print(f"\n[PERF] Auto-classify 100 tickets: {elapsed_ms:.2f} ms")
    assert elapsed_ms < 500.0, f"Expected < 500ms, got {elapsed_ms:.2f}ms"


def test_perf_concurrent_mixed_workload(client: TestClient) -> None:
    """30 concurrent mixed GET/POST requests must complete in < 3.0s with zero errors."""
    # Seed 5 tickets so GET requests return realistic payloads
    for i in range(5):
        r = client.post("/tickets?auto_classify=true", json=_perf_payload(i))
        assert r.status_code == 201

    def _run_request(req_idx: int) -> int:
        if req_idx % 2 == 0:
            r = client.post("/tickets?auto_classify=true", json=_perf_payload(100 + req_idx))
            return r.status_code
        r = client.get("/tickets?limit=50")
        return r.status_code

    start = time.perf_counter()
    statuses: list[int] = []
    with ThreadPoolExecutor(max_workers=15) as executor:
        futures = [executor.submit(_run_request, i) for i in range(30)]
        for future in as_completed(futures):
            statuses.append(future.result())
    elapsed = time.perf_counter() - start

    assert len(statuses) == 30
    assert all(code in (200, 201) for code in statuses), f"Unexpected codes: {statuses}"
    print(f"\n[PERF] 30 concurrent mixed GET/POST requests: {elapsed * 1000:.2f} ms")
    assert elapsed < 3.0, f"Expected < 3.0s, got {elapsed:.3f}s"
