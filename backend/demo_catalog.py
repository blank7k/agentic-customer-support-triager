"""Build a read-only application snapshot from the local fictional shop."""
import sqlite3
from contextlib import closing
from pathlib import Path

WINDOW_DAYS = 10
REVIEW_CENTS = 7000


def money(cents):
    return str(cents // 100) if cents % 100 == 0 else f"{cents // 100}.{cents % 100:02d}"


def describe(row):
    oid, label, days = row["id"], row["label"], row["days_since_delivery"]
    amount = money(row["cents"])
    transit = days is None
    expired = not transit and days > WINDOW_DAYS
    review = not transit and not expired and row["cents"] > REVIEW_CENTS
    duplicate = row["settled"] == 2
    if transit:
        status = f"Your {label} is at {row['location']}"
        shipping = [status, row["delay"], "The carrier expects it " + row["eta"],
                    f"If it misses that deadline, open a shipping ticket for order {oid} and ask for the latest carrier scan."]
        refund = f"Wait for delivery before requesting a return. The {WINDOW_DAYS}-day window begins at delivery."
    else:
        age = {0: "today", 1: "yesterday"}.get(days, f"{days} days ago")
        status = f"The carrier marked the {label} delivered {age} at {row['location']}"
        shipping = [status, "Have you checked that location?"]
        if expired:
            refund = f"The {WINDOW_DAYS}-day return window has closed. Open a ticket if the delivery date is incorrect."
        elif review:
            refund = f"The ${amount} return needs manager approval. No money has moved."
        else:
            refund = f"Open a return ticket for order {oid}."
            if label == "shoes":
                refund += " Keep the shoes unworn with their tags."
        if days == WINDOW_DAYS:
            refund = "Today is the last day of the return window. " + refund
    if duplicate:
        purchase = "one pair of shoes" if label == "shoes" else f"one {label}"
        billing = [f"I found two settled ${amount} payments for {purchase}",
                   f"Please open a billing ticket for order {oid} to verify the second payment. Leave out card details."]
    elif row["pending"]:
        billing = [f"One ${amount} payment cleared for the {label}", "A second entry is pending",
                   "If both settle, open a billing ticket with the transaction dates. Leave out card details."]
    else:
        billing = [f"One ${amount} payment cleared for the {label}", "Is any second entry pending or settled?"]
    return dict(item=row["item"], amount=amount, transit=transit, expired=expired,
                duplicate=duplicate, review=review, status=status, eta=row["eta"], delay=row["delay"],
                sections={"shipping": shipping, "billing": billing},
                shipping=". ".join(shipping), billing=". ".join(billing), refund=status+". "+refund,
                approved=f"The manager approved your ${amount} return for order {oid} ({row['item']}). This demo does not transfer money.",
                declined=f"The manager declined the return for order {oid}. No refund was issued. You can open a support ticket for another review.")


def load_orders():
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(Path(__file__).with_name("demo_orders.sql").read_text(encoding="utf-8"))
        rows = db.execute("""
            SELECT o.*, SUM(p.status='settled') AS settled, SUM(p.status='pending') AS pending
            FROM orders o LEFT JOIN payments p ON p.order_id=o.id GROUP BY o.id ORDER BY o.id
        """)
        result = {}
        for row in rows:
            if row["settled"] not in (1, 2) or row["pending"] not in (0, 1) or row["settled"] + row["pending"] > 2:
                raise ValueError("Unsupported payment history in demo orders")
            result[row["id"]] = describe(row)
        return result
