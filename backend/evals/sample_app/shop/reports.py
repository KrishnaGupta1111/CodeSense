from shop.auth import require_admin
from shop.db import fetch_all, fetch_one


def sales_by_day(current_user, start, end):
    require_admin(current_user)
    return fetch_all(
        "SELECT date(created_at) AS day, SUM(total_cents) AS total_cents FROM orders "
        "WHERE created_at BETWEEN ? AND ? GROUP BY day",
        (start, end),
    )


def average_order(current_user):
    require_admin(current_user)
    row = fetch_one("SELECT COUNT(*) AS orders, SUM(total_cents) AS total_cents FROM orders")
    if row["orders"] == 0:
        return 0
    return row["total_cents"] // row["orders"]


def best_sellers(current_user, limit=10):
    require_admin(current_user)
    return fetch_all(
        "SELECT p.name, SUM(i.quantity) AS sold FROM order_items i JOIN products p ON p.id = i.product_id "
        "GROUP BY p.id ORDER BY sold DESC LIMIT ?",
        (limit,),
    )
