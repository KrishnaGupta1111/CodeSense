from shop.auth import require_login
from shop.db import fetch_all, get_db


def add_review(current_user, product_id, stars, text):
    require_login(current_user)
    if not 1 <= stars <= 5:
        raise ValueError("stars must be 1 to 5")
    db = get_db()
    db.execute(
        "INSERT INTO reviews (user_id, product_id, stars, text) VALUES (?, ?, ?, ?)",
        (current_user["id"], product_id, stars, text),
    )
    db.commit()


def product_reviews(product_id):
    return fetch_all("SELECT user_id, stars, text FROM reviews WHERE product_id = ?", (product_id,))
