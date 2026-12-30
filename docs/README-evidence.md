# Submission evidence checklist

The report now includes a deliberately long, order-level table using all seeded rows. The test suite checks the generated PDF's page count and repeated order-table headers.

Before final submission:

1. Follow the README quick start on a clean Python 3.10+ environment.
2. Run `python seed.py` twice and confirm the order count remains 200.
3. Start the API, call `POST /reports`, and download the returned file URL.
4. Open the PDF and confirm the summary, product breakdown, and complete order table render across multiple pages without clipped rows.
5. Run `pytest -q` after installing Playwright Chromium. The PDF test checks for at least three pages and verifies the repeated `Order ID` header on pages containing the long order table.
6. Capture page 1 from that actual generated PDF as `docs/report-page-1.png`.
7. Confirm `report.db`, `reports/`, and generated PDF files do not appear in Git status.

The screenshot is deliberately not fabricated: add the actual first-page screenshot after running the application in an environment with Chromium installed.
