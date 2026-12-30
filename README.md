# PDF Report Generator

A Python 3.10+ implementation of FlyRank Backend Track Week 4 Assignment A8. It turns a seeded SQLite shop dataset into a multi-page PDF using SQL aggregation, an HTML template, and Playwright/Chromium. FastAPI stores the generated artifact on disk and serves it by URL.

## Stack
- Python 3.10+, FastAPI, Uvicorn
- SQLite via the Python standard library
- Playwright (Chromium) for HTML-to-PDF
- pytest and FastAPI TestClient

## Quick start

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
python seed.py
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs. Health check: `curl http://127.0.0.1:8000/health`.

Generate and download:

```bash
curl -i -X POST http://127.0.0.1:8000/reports
# Copy the id from the JSON response:
curl -L -o sales-report.pdf http://127.0.0.1:8000/reports/REPORT_ID/file
curl http://127.0.0.1:8000/reports/REPORT_ID
curl http://127.0.0.1:8000/reports
```

The first request of the day returns HTTP 201. A repeat returns HTTP 200 with the same report ID and link. Send `{"force": true}` to explicitly create a fresh report.

## Dataset and seeding

This project uses **Option A — the little shop** from the assignment. The seed script creates 200 deterministic sample orders across six products, with amounts from $5–$200 and dates spanning the last 30 days. It deletes existing rows before inserting, so running it repeatedly leaves exactly 200 rows. The database is created locally as `report.db`; it is intentionally not committed.

```bash
python seed.py
python -c "from app.database import get_connection; c=get_connection(); print(c.execute('SELECT COUNT(*) FROM orders').fetchone()[0]); c.close()"
```

## Aggregation SQL

The report data is produced by these four queries in `app/reporting.py`:

```sql
-- 1. Total order count and revenue
SELECT COUNT(*) AS total_orders, ROUND(COALESCE(SUM(amount), 0), 2) AS total_revenue
FROM orders;

-- 2. Top five products by revenue
SELECT product, COUNT(*) AS order_count, ROUND(SUM(amount), 2) AS revenue
FROM orders
GROUP BY product
ORDER BY revenue DESC
LIMIT 5;

-- 3. Orders per day for the last seven days (including empty days)
SELECT date(created_at) AS day, COUNT(*) AS order_count,
       ROUND(SUM(amount), 2) AS revenue
FROM orders
WHERE date(created_at) >= date('now', '-6 days')
GROUP BY date(created_at)
ORDER BY day;

-- 4. Revenue breakdown by product
SELECT product, COUNT(*) AS order_count, ROUND(SUM(amount), 2) AS revenue,
       ROUND(AVG(amount), 2) AS average_order_value
FROM orders
GROUP BY product
ORDER BY revenue DESC;
```

The API response and PDF use the same `get_report_data()` result, keeping the displayed totals and tables consistent.

## API

| Method | Route | Behavior |
|---|---|---|
| GET | `/health` | `{"status":"ok"}` |
| POST | `/reports` | Generate report (201), or reuse today's report (200); `force: true` bypasses reuse |
| GET | `/reports` | List report records and file links |
| GET | `/reports/{id}` | Fetch one record; unknown ID returns 404 |
| GET | `/reports/{id}/file` | Stream the PDF from disk; unknown/missing file returns 404 |

Example POST response:

```json
{"id":"<uuid>","file":"/reports/<uuid>/file","created_at":"<UTC ISO timestamp>","reused":false}
```

**Store and link:** JSON endpoints return metadata and a URL, never PDF bytes. The file itself remains in `reports/` and is streamed only by the download endpoint.

## Idempotency

The daily check protects against accidental duplicate work when a user double-clicks, a browser retries, or a client repeats a timed-out request. Without it, a payment/reporting workflow could charge a customer or send the same customer communication twice. SQLite's `BEGIN IMMEDIATE` serializes the check-and-create critical section across concurrent requests in this single-process app.

## Rendering and page breaks

Playwright prints an HTML report to PDF with A4 pages, repeating table headers, and row-level page-break avoidance. The summary, product breakdown, and complete 200-row order-detail table are separated into sections. The order-detail table is deliberately long enough to span multiple pages; its `<thead>` repeats on each page and each `<tr>` is kept intact. A PDF integration test parses the generated file and checks that the report has at least three pages and that the `Order ID` header appears on each page occupied by the long table. Generated PDFs and the database are local runtime artifacts and are excluded by `.gitignore`.

## Tests

```bash
pytest -q
```

Tests cover health, seeding idempotency, aggregation (including all 200 detail rows), report creation/reuse/force, record lookup, unknown IDs, file download, PDF page count, and repeated long-table headers. PDF integration tests require the Chromium browser installed with Playwright and use `pypdf` to inspect the generated PDF.

## Assignment checkpoint evidence

- Stage 0: `GET /health` returns 200; install Chromium with `python -m playwright install chromium`.
- Stage 1: `python seed.py` can be run twice and leaves exactly 200 rows.
- Stage 2: four aggregation queries are documented above and centralized in `get_report_data()`.
- Stage 3: `app/pdf.py` renders the summary, product breakdown, and all 200 orders through Playwright. The order table spans multiple pages with a repeating `<thead>` and `break-inside: avoid` rows; the PDF test checks page count and repeated headers.
- Stage 4: `POST /reports` creates a PDF on disk and returns an ID/link; metadata and file bytes are separate endpoints. Move rendering to a background worker when report generation becomes long-running or concurrent traffic makes request latency unacceptable.
- Stage 5: repeated same-day POST requests reuse the same ID and PDF; `force: true` creates a new one.
- Stage 6: this public repository contains source, tests, setup, SQL, and API proof commands. The required screenshot of page 1 must still be captured from a locally generated PDF and added as `docs/report-page-1.png` before final hand-in; no screenshot is fabricated in this repository.

### POST → download proof (run locally)

```bash
POST_RESULT=$(curl -s -X POST http://127.0.0.1:8000/reports)
echo "$POST_RESULT"
REPORT_ID=$(python -c 'import json,sys; print(json.load(sys.stdin)["id"])' <<< "$POST_RESULT")
curl -f -o report-proof.pdf "http://127.0.0.1:8000/reports/$REPORT_ID/file"
file report-proof.pdf
```

For the double-click proof, run the POST command twice. Both responses should show the same ID and `reused` should be true on the second response. A forced POST returns a new ID.

## AI vs me (assignment bonus reflection)

**Prompt used:** “Build a Python 3.10+ FastAPI service for the FlyRank A8 PDF report generator using SQLite and Playwright. Use a 200-row shop orders dataset. Implement repeatable seeding, four SQL aggregations (total count/revenue, top five products, daily totals for seven days, product breakdown), a two-page HTML-to-PDF report with repeating table headers and safe row breaks, POST/GET/list/download endpoints, same-day idempotency with a force override, tests, and complete setup documentation. Keep generated database and PDF artifacts out of Git.”

**Concrete implementation decisions to review against an independently generated version:**
1. The daily idempotency check and report insert are guarded by SQLite `BEGIN IMMEDIATE`, so concurrent requests cannot both pass the check in this single-database deployment.
2. The PDF uses a deliberate summary/detail page split, repeated table headers, and `break-inside: avoid` rather than relying on an uncontrolled long page.
3. The API returns metadata and file links separately from the PDF stream, and tests verify the 201/200/force/404 behaviors.

**Rematch note:** this repository is the AI-assisted implementation of the specification above. A genuine second implementation, diff, and observed comparison have not been performed; do not present the bullets above as measured differences from a separate codebase.

## Repository hygiene

`report.db`, `reports/*.pdf`, virtual environments, caches, and local environment files are ignored. The seed script is the reproducible recipe for the data.
