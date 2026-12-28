import sqlite3


def get_db():
    db = sqlite3.connect("shop.db")
    db.row_factory = sqlite3.Row
    return db


def fetch_one(sql, params=()):
    # returns None when there is no such row
    return get_db().execute(sql, params).fetchone()


def fetch_all(sql, params=()):
    return get_db().execute(sql, params).fetchall()
