from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.database import get_connection


def get_report_data() -> dict:
    """Return report aggregates and all detail rows from one database read."""
    connection = get_connection()
    try:
        totals = dict(connection.execute(
            """
            SELECT COUNT(*) AS total_orders,
                   ROUND(COALESCE(SUM(amount), 0), 2) AS total_revenue,
                   ROUND(COALESCE(AVG(amount), 0), 2) AS average_order_value
            FROM orders
            """
        ).fetchone())

        top_products = [dict(row) for row in connection.execute(
            """
            SELECT product, COUNT(*) AS order_count,
                   ROUND(SUM(amount), 2) AS revenue
            FROM orders
            GROUP BY product
            ORDER BY revenue DESC
            LIMIT 5
            """
        ).fetchall()]

        daily_rows = [dict(row) for row in connection.execute(
            """
            SELECT date(created_at) AS day, COUNT(*) AS order_count,
                   ROUND(SUM(amount), 2) AS revenue
            FROM orders
            WHERE date(created_at) >= date('now', '-6 days')
            GROUP BY date(created_at)
            ORDER BY day
            """
        ).fetchall()]
        daily_map = {row["day"]: row for row in daily_rows}
        today = datetime.now(timezone.utc).date()
        daily = [
            daily_map.get((today - timedelta(days=offset)).isoformat(),
                          {"day": (today - timedelta(days=offset)).isoformat(),
                           "order_count": 0, "revenue": 0})
            for offset in range(6, -1, -1)
        ]

        product_breakdown = [dict(row) for row in connection.execute(
            """
            SELECT product, COUNT(*) AS order_count,
                   ROUND(SUM(amount), 2) AS revenue,
                   ROUND(AVG(amount), 2) AS average_order_value
            FROM orders
            GROUP BY product
            ORDER BY revenue DESC
            """
        ).fetchall()]

        # Keep every source order for the deliberately long, paginated PDF table.
        orders = [dict(row) for row in connection.execute(
            """
            SELECT id, customer, product, amount, created_at
            FROM orders
            ORDER BY created_at DESC, id DESC
            """
        ).fetchall()]

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "totals": totals,
            "top_products": top_products,
            "daily": daily,
            "product_breakdown": product_breakdown,
            "orders": orders,
        }
    finally:
        connection.close()
