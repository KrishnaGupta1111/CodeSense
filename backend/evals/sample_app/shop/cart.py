from shop.db import fetch_all, get_db
from shop.products import get_product


def add_to_cart(user_id, product_id, quantity):
    if quantity < 1:
        raise ValueError("quantity must be at least 1")
    product = get_product(product_id)
    if product is None:
        raise ValueError("no such product")
    db = get_db()
    db.execute("INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?)", (user_id, product_id, quantity))
    db.commit()


def cart_items(user_id):
    return fetch_all(
        "SELECT p.id, p.name, p.price_cents, c.quantity FROM cart_items c "
        "JOIN products p ON p.id = c.product_id WHERE c.user_id = ?",
        (user_id,),
    )


def cart_total(items):
    # in cents, like every amount in the shop
    return sum(item["price_cents"] * item["quantity"] for item in items)


def clear_cart(user_id):
    db = get_db()
    db.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
    db.commit()
