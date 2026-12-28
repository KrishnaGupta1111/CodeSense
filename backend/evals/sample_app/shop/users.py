from shop.auth import check_password, hash_password, require_admin, require_login
from shop.db import fetch_one, get_db


def get_user(user_id):
    return fetch_one("SELECT id, name, email, is_admin FROM users WHERE id = ?", (user_id,))


def delete_user(current_user, user_id):
    require_admin(current_user)
    db = get_db()
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()


def make_admin(current_user, user_id):
    require_admin(current_user)
    db = get_db()
    db.execute("UPDATE users SET is_admin = 1 WHERE id = ?", (user_id,))
    db.commit()


def change_password(current_user, old_password, new_password):
    require_login(current_user)
    row = fetch_one("SELECT password FROM users WHERE id = ?", (current_user["id"],))
    if not check_password(old_password, row["password"]):
        raise ValueError("wrong password")
    db = get_db()
    db.execute("UPDATE users SET password = ? WHERE id = ?", (hash_password(new_password), current_user["id"]))
    db.commit()
