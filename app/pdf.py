from __future__ import annotations

from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

from app.database import REPORTS_DIR


def _money(value: float) -> str:
    return f"${value:,.2f}"


def build_report_html(data: dict) -> str:
    totals = data["totals"]
    top_rows = "".join(
        f"<tr><td>{escape(row['product'])}</td><td>{row['order_count']}</td><td>{_money(row['revenue'])}</td></tr>"
        for row in data["top_products"]
    )
    daily_rows = "".join(
        f"<tr><td>{row['day']}</td><td>{row['order_count']}</td><td>{_money(row['revenue'])}</td></tr>"
        for row in data["daily"]
    )
    breakdown_rows = "".join(
        f"<tr><td>{escape(row['product'])}</td><td>{row['order_count']}</td>"
        f"<td>{_money(row['revenue'])}</td><td>{_money(row['average_order_value'])}</td></tr>"
        for row in data["product_breakdown"]
    )
    order_rows = "".join(
        f"<tr><td>{row['id']}</td><td>{escape(row['customer'])}</td>"
        f"<td>{escape(row['product'])}</td><td>{_money(row['amount'])}</td>"
        f"<td>{escape(row['created_at'])}</td></tr>"
        for row in data["orders"]
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Shop Performance Report</title>
<style>
@page {{ size: A4; margin: 18mm 16mm 20mm; }}
* {{ box-sizing: border-box; }}
body {{ font: 10pt/1.45 Arial, sans-serif; color: #172033; }}
header {{ border-bottom: 3px solid #315efb; padding-bottom: 14px; margin-bottom: 22px; }}
.eyebrow {{ color: #315efb; text-transform: uppercase; letter-spacing: 2px; font-size: 8pt; font-weight: bold; }}
h1 {{ font-size: 26pt; margin: 6px 0; }}
h2 {{ font-size: 15pt; margin: 20px 0 8px; }}
.muted {{ color: #687386; }}
.cards {{ display: flex; gap: 12px; margin: 20px 0; }}
.card {{ flex: 1; background: #f2f5ff; border-radius: 8px; padding: 14px; }}
.card strong {{ display: block; font-size: 19pt; margin-top: 5px; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 8px; }}
thead {{ display: table-header-group; }}
tr {{ break-inside: avoid; page-break-inside: avoid; }}
th {{ background: #172b4d; color: white; text-align: left; }}
th, td {{ padding: 7px 8px; border-bottom: 1px solid #dce2ed; }}
tbody tr:nth-child(even) {{ background: #f6f8fb; }}
.orders-table {{ font-size: 8pt; }}
.orders-table th, .orders-table td {{ padding: 5px 6px; }}
.page-break {{ break-before: page; page-break-before: always; }}
footer {{ position: fixed; bottom: -12mm; left: 0; right: 0; color: #7b8495; font-size: 8pt; }}
</style></head><body>
<header><div class="eyebrow">Commerce analytics · Weekly snapshot</div>
<h1>Shop Performance Report</h1><div class="muted">Generated {escape(data['generated_at'])} · Sample shop dataset</div></header>
<p>This report summarizes order volume, revenue, product performance, and the most recent seven days.</p>
<div class="cards">
<div class="card">Total orders<strong>{totals['total_orders']:,}</strong></div>
<div class="card">Total revenue<strong>{_money(totals['total_revenue'])}</strong></div>
<div class="card">Average order<strong>{_money(totals['average_order_value'])}</strong></div>
</div>
<h2>Top five products by revenue</h2>
<table><thead><tr><th>Product</th><th>Orders</th><th>Revenue</th></tr></thead><tbody>{top_rows}</tbody></table>
<h2>Daily activity · Last seven days</h2>
<table><thead><tr><th>Date</th><th>Orders</th><th>Revenue</th></tr></thead><tbody>{daily_rows}</tbody></table>
<section class="page-break"><div class="eyebrow">Detailed results</div><h1>Product breakdown</h1>
<p class="muted">Revenue and average order value by product across the complete seeded dataset.</p>
<table><thead><tr><th>Product</th><th>Orders</th><th>Revenue</th><th>Average order</th></tr></thead><tbody>{breakdown_rows}</tbody></table>
<h2>Methodology</h2><p>Metrics are calculated directly from the SQLite <code>orders</code> table. Revenue is the sum of order amounts. Product rankings are sorted by revenue descending. Daily activity covers today and the previous six calendar days.</p></section>
<section class="page-break"><div class="eyebrow">Source data · {len(data['orders'])} records</div>
<h1>All orders</h1><p class="muted">Every order in the source dataset. Column headings repeat on each printed page, and each row is kept together across page breaks.</p>
<table class="orders-table"><thead><tr><th>Order ID</th><th>Customer</th><th>Product</th><th>Amount</th><th>Created (UTC)</th></tr></thead>
<tbody>{order_rows}</tbody></table></section>
<footer>PDF Report Generator · FlyRank Backend Track · A8</footer>
</body></html>"""


def render_pdf(data: dict, report_id: str) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    destination = REPORTS_DIR / f"{report_id}.pdf"
    html = build_report_html(data)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page()
            page.set_content(html, wait_until="load")
            page.pdf(
                path=str(destination),
                format="A4",
                print_background=True,
                display_header_footer=False,
                prefer_css_page_size=True,
            )
        finally:
            browser.close()
    return destination
