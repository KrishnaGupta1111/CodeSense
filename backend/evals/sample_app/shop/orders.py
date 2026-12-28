from shop.auth import NotAllowed, require_admin, require_login
from shop.cart import cart_items, cart_total, clear_cart
from shop.db import fetch_all, fetch_one, get_db
from shop.payments import charge, refund


def checkout(current_user, card_token):
    require_login(current_user)
    items = cart_items(current_user["id"])
    if not items:
        raise ValueError("the cart is empty")
    total_cents = cart_total(items)
    payment_id = charge(card_token, total_cents)
    db = get_db()
    db.execute(
        "INSERT INTO orders (user_id, total_cents, payment_id, status) VALUES (?, ?, ?, 'paid')",
        (current_user["id"], total_cents, payment_id),
    )
    db.commit()
    clear_cart(current_user["id"])


def get_order(current_user, order_id):
    require_login(current_user)
    order = fetch_one("SELECT id, user_id, total_cents, payment_id, status FROM orders WHERE id = ?", (order_id,))
    if order is None:
        raise ValueError("no such order")
    if order["user_id"] != current_user["id"] and not current_user["is_admin"]:
        raise NotAllowed("not your order")
    return order


def my_orders(current_user):
    require_login(current_user)
    return fetch_all("SELECT id, total_cents, status FROM orders WHERE user_id = ?", (current_user["id"],))


def cancel_order(current_user, order_id):
    order = get_order(current_user, order_id)
    if order["status"] != "paid":
        raise ValueError("only paid orders can be cancelled")
    refund(order["payment_id"], order["total_cents"])
    db = get_db()
    db.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,))
    db.commit()


def mark_shipped(current_user, order_id):
    require_admin(current_user)
    db = get_db()
    db.execute("UPDATE orders SET status = 'shipped' WHERE id = ?", (order_id,))
    db.commit()
