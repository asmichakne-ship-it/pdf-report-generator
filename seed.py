from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from app.database import get_connection, initialize_database

PRODUCTS = ["Wireless Mouse", "Mechanical Keyboard", "USB-C Hub", "Laptop Stand", "Webcam", "Headphones"]
CUSTOMERS = ["Aarav", "Diya", "Ishaan", "Meera", "Kabir", "Anaya", "Vivaan", "Sara", "Arjun", "Ira"]


def seed_orders(count: int = 200, seed: int = 42) -> int:
    """Replace the orders table with a deterministic sample dataset."""
    initialize_database()
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    rows = []
    for _ in range(count):
        created = now - timedelta(
            days=rng.randrange(30),
            hours=rng.randrange(24),
            minutes=rng.randrange(60),
        )
        rows.append((
            rng.choice(CUSTOMERS),
            rng.choice(PRODUCTS),
            round(rng.uniform(5, 200), 2),
            created.isoformat(timespec="seconds"),
        ))

    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("DELETE FROM orders")
        connection.executemany(
            "INSERT INTO orders (customer, product, amount, created_at) VALUES (?, ?, ?, ?)",
            rows,
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return len(rows)


if __name__ == "__main__":
    print(f"Seeded {seed_orders()} orders into report.db")
