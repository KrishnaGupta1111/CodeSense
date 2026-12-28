from shop.auth import require_admin
from shop.db import fetch_all, fetch_one, get_db

PAGE_SIZE = 20


def get_product(product_id):
    # None if it doesn't exist
    return fetch_one("SELECT id, name, price_cents, stock FROM products WHERE id = ?", (product_id,))


def list_products(page=1):
    # the first page is 1
    offset = (page - 1) * PAGE_SIZE
    return fetch_all("SELECT id, name, price_cents FROM products ORDER BY id LIMIT ? OFFSET ?", (PAGE_SIZE, offset))


def create_product(current_user, name, price_cents):
    require_admin(current_user)
    if price_cents <= 0:
        raise ValueError("price must be positive")
    db = get_db()
    db.execute("INSERT INTO products (name, price_cents, stock) VALUES (?, ?, 0)", (name, price_cents))
    db.commit()


def update_price(current_user, product_id, price_cents):
    require_admin(current_user)
    if price_cents <= 0:
        raise ValueError("price must be positive")
    db = get_db()
    db.execute("UPDATE products SET price_cents = ? WHERE id = ?", (price_cents, product_id))
    db.commit()


def delete_product(current_user, product_id):
    require_admin(current_user)
    db = get_db()
    db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    db.commit()
