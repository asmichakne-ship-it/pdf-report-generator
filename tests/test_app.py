from __future__ import annotations

from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app import database
from app.main import app
from app.reporting import get_report_data
from seed import seed_orders


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    reports_path = tmp_path / "reports"
    monkeypatch.setattr(database, "DATABASE_PATH", db_path)
    monkeypatch.setattr(database, "REPORTS_DIR", reports_path)
    # Keep the PDF renderer and API aligned with the isolated test directory.
    from app import pdf, main
    monkeypatch.setattr(pdf, "REPORTS_DIR", reports_path)
    monkeypatch.setattr(main, "REPORTS_DIR", reports_path)
    database.initialize_database()
    seed_orders()
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_seed_is_repeatable_and_exact(client):
    seed_orders()
    connection = database.get_connection()
    try:
        assert connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 200
    finally:
        connection.close()


def test_report_aggregations(client):
    data = get_report_data()
    assert data["totals"]["total_orders"] == 200
    assert data["totals"]["total_revenue"] > 0
    assert len(data["top_products"]) <= 5
    assert len(data["daily"]) == 7
    assert len(data["product_breakdown"]) == 6
    assert len(data["orders"]) == 200
    assert {"id", "customer", "product", "amount", "created_at"} <= set(data["orders"][0])


def test_create_reuse_force_and_download(client):
    first = client.post("/reports")
    assert first.status_code == 201
    first_data = first.json()
    assert first_data["reused"] is False

    second = client.post("/reports")
    assert second.status_code == 200
    assert second.json()["id"] == first_data["id"]
    assert second.json()["reused"] is True

    download = client.get(first_data["file"])
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content.startswith(b"%PDF")

    # The report must be genuinely multi-page, and the long order table's
    # column headings must repeat on every page occupied by that table.
    pdf = PdfReader(BytesIO(download.content))
    page_texts = [(page.extract_text() or "") for page in pdf.pages]
    assert len(page_texts) >= 3
    order_table_pages = [
        text for text in page_texts
        if "Order ID" in text or "All orders" in text
    ]
    assert len(order_table_pages) >= 2
    assert all("Order ID" in text for text in order_table_pages)

    forced = client.post("/reports", json={"force": True})
    assert forced.status_code == 201
    assert forced.json()["id"] != first_data["id"]


def test_report_lookup_and_unknown_id(client):
    created = client.post("/reports").json()
    assert client.get(f"/reports/{created['id']}").status_code == 200
    assert client.get("/reports/not-a-real-id").status_code == 404
    assert client.get("/reports/not-a-real-id/file").status_code == 404


def test_list_reports(client):
    client.post("/reports")
    result = client.get("/reports")
    assert result.status_code == 200
    assert len(result.json()["reports"]) == 1
