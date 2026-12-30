# Submission evidence checklist

The project is configured to produce all required artifacts locally. Before final submission:

1. Follow the README quick start on a clean Python 3.10+ environment.
2. Run `python seed.py` twice and confirm the order count remains 200.
3. Start the API, call `POST /reports`, and download the returned file URL.
4. Open the PDF and confirm it contains at least two pages and no clipped table rows.
5. Capture page 1 from the generated PDF as `docs/report-page-1.png`.
6. Run `pytest -q` after installing Playwright Chromium.
7. Confirm `report.db`, `reports/`, and generated PDF files do not appear in Git status.

The screenshot is deliberately not fabricated: add the actual first-page screenshot after running the application in an environment with Chromium installed.
