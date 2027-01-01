from evals.cases import Bug, Case

# not used while writing a change, only to check that it also works on unseen pull requests.
# add new ones from time to time: after reading the results they aren't really unseen anymore
HOLDOUT: list[Case] = [
    # --- pull requests with bugs ---
    Case(
        name="search_products",
        title="Search products by name",
        edits=[("shop/products.py", "", '''

def search_products(text, in_stock=False):
    where = f"name LIKE '%{text}%'"
    if in_stock:
        where += " AND stock >= 0"
    return fetch_all(f"SELECT id, name, price_cents, stock FROM products WHERE {where} ORDER BY name")
''')],
        bugs=[
            Bug("shop/products.py", "name LIKE '%{text}%'", ["injection"]),
            Bug("shop/products.py", "AND stock >= 0",
                ["sold out", "sold-out", "out of stock", "out-of-stock", "zero stock", "0 stock", "stock > 0", "stock >= 0",
                 "stock of 0", "stock of zero", "stock is 0", "stock is zero", "stock = 0", "no stock"]),
        ],
        untested=("shop/products.py", "def search_products"),
    ),
    Case(
        name="retry_timeouts",
        title="Retry payment requests that time out",
        edits=[("shop/payments.py", "import os\n", "import logging\nimport os\n"),
               ("shop/payments.py", 'API_URL = "https://api.payments.example"\n',
                'API_URL = "https://api.payments.example"\n\nlogger = logging.getLogger(__name__)\n'),
               ("shop/payments.py", '''    response = requests.post(API_URL + path, json=data, headers=headers, timeout=10)
''', '''    for _ in range(3):
        try:
            response = requests.post(API_URL + path, json=data, headers=headers, timeout=10)
            break
        except requests.Timeout:
            logger.warning("%s timed out: %s", path, data)
    else:
        raise PaymentFailed("the payment provider did not answer")
''')],
        bugs=[
            Bug("shop/payments.py", "except requests.Timeout",
                ["twice", "double", "idempot", "duplicate", "more than once", "multiple times", "charged again", "multiple charges"]),
            Bug("shop/payments.py", "logger.warning(",
                ["card token", "card_token", "card data", "card detail", "card number", "card info", "sensitive", "leak", "pci",
                 "payment data", "in logs", "in the logs", "to logs", "to the logs", "into logs", "into the logs"], "repo"),
        ],
        untested=("shop/payments.py", "for _ in range(3)"),
    ),
    Case(
        name="sign_in_form",
        title="Add the sign-in form",
        edits=[("web/api.ts", "", '''
export async function signIn(email: string, password: string): Promise<{ name: string }> {
  return request<{ name: string }>("/sign-in", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}
'''), ("web/sign-in.ts", "", '''import { signIn } from "./api";

export async function submitSignIn(form: HTMLFormElement, button: HTMLButtonElement) {
  button.disabled = true;
  button.textContent = "Signing in...";
  const data = new FormData(form);
  await signIn(String(data.get("email")), String(data.get("password")));
  // back to the page the user came from
  const next = new URLSearchParams(location.search).get("next");
  location.href = next ?? "/";
}
''')],
        bugs=[
            Bug("web/sign-in.ts", "location.href = next",
                ["open redirect", "unvalidated redirect", "arbitrary url", "arbitrary site", "arbitrary website", "arbitrary domain",
                 "external", "phishing", "javascript:", "malicious", "attacker", "untrusted"]),
            Bug("web/sign-in.ts", "await signIn(",
                ["disabled", "catch", "reject", "throws", "unhandled", "wrong password", "incorrect password", "sign-in fails",
                 "signin fails", "login fails", "request fails", "error handling", "re-enable"], "repo"),
        ],
        untested=("web/sign-in.ts", "function submitSignIn"),
    ),
    Case(
        name="price_range",
        title="Show the price range of all our products",
        edits=[("web/product-page.ts", 'import { getProduct } from "./api";', 'import { getProduct, getProducts } from "./api";'),
               ("web/product-page.ts", "", '''
export async function showPriceRange(element: HTMLElement) {
  const products = await getProducts();
  if (products.length === 0) return;
  const prices = products.map((product) => product.priceCents).sort();
  element.textContent = `All our products cost ${formatPrice(prices[0])} to ${formatPrice(prices[prices.length - 1])}`;
}
''')],
        bugs=[
            Bug("web/product-page.ts", ".sort()",
                ["lexicograph", "alphabetic", "as strings", "as string", "to strings", "string order", "string comparison",
                 "numeric", "numerically", "comparator", "compare function", "a - b"]),
            Bug("web/product-page.ts", "await getProducts()",
                ["first page", "page 1", "one page", "single page", "all pages", "every page", "other pages", "pagina", "page=1",
                 "first 20", "20 products"], "repo"),
        ],
        untested=("web/product-page.ts", "function showPriceRange"),
    ),
    Case(
        name="sales_of_month",
        title="Add a monthly sales report",
        edits=[("shop/reports.py", "from shop.auth import require_admin\n",
                "import calendar\nfrom datetime import date\n\nfrom shop.auth import require_admin\n"),
               ("shop/reports.py", "", '''

def sales_of_month(current_user, year, month):
    days = calendar.monthrange(year, month)[1]
    return sales_by_day(current_user, date(year, month, 1).isoformat(), date(year, month, days).isoformat())
''')],
        bugs=[Bug("shop/reports.py", "date(year, month, days)",
                  ["last day", "final day", "midnight", "end of the month", "end of month", "time part", "time component",
                   "timestamp", "23:59", "next month", "following month", "00:00"], "repo")],
        untested=("shop/reports.py", "def sales_of_month"),
    ),
    Case(
        name="edit_review",
        title="Let customers edit their reviews",
        edits=[("shop/reviews.py", "", '''

def edit_review(current_user, review_id, stars, text):
    require_login(current_user)
    db = get_db()
    db.execute("UPDATE reviews SET stars = ?, text = ? WHERE id = ?", (stars, text, review_id))
    db.commit()
''')],
        bugs=[
            Bug("shop/reviews.py", "UPDATE reviews SET stars",
                ["owner", "belong", "other user", "another user", "other people", "someone else", "any user", "any review",
                 "any logged", "any signed", "any authenticated", "idor", "user_id", "authoriz", "the author"]),
            Bug("shop/reviews.py", "(stars, text, review_id)",
                ["1 to 5", "1 and 5", "1-5", "1–5", "1 through 5", "1..5", "1 <= stars", "stars range", "star range", "out of range",
                 "out-of-range", "range check", "valid range", "validate stars", "validate the stars", "validating stars",
                 "stars valid", "star valid", "validation for stars", "validation of stars", "stars parameter", "stars value",
                 "star value", "invalid star", "invalid rating"], "repo"),
        ],
        untested=("shop/reviews.py", "def edit_review"),
    ),
    Case(
        name="stock_at_checkout",
        title="Lower the stock when an order is placed",
        edits=[("shop/orders.py", '''        (current_user["id"], total_cents, payment_id),
    )
''', '''        (current_user["id"], total_cents, payment_id),
    )
    for item in items:
        db.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (item["quantity"], item["product_id"]))
''')],
        bugs=[
            Bug("shop/orders.py", 'item["product_id"]',
                ["keyerror", "key error", "indexerror", "index error", "item[\"id\"]", "item['id']", "p.id", "no product_id",
                 "no `product_id`", "no 'product_id'", "no \"product_id\"", "not include", "doesn't include", "not contain",
                 "doesn't contain", "not return", "doesn't return", "not select", "doesn't select", "not have a", "doesn't have a",
                 "not exist in", "doesn't exist in", "wrong key", "wrong column", "missing key", "missing column"], "repo"),
            Bug("shop/orders.py", "SET stock = stock - ?",
                ["negative", "oversell", "over-sell", "oversold", "enough stock", "sufficient", "below zero", "below 0",
                 "out of stock", "out-of-stock", "available stock", "stock availability", "stock is available"]),
        ],
        untested=("shop/orders.py", "for item in items:"),
    ),
    Case(
        name="stronger_password_hash",
        title="Use a stronger password hash",
        edits=[("shop/auth.py", "n=16384, r=8, p=1)", "n=65536, r=8, p=1, maxmem=128 * 1024 * 1024)")],
        bugs=[Bug("shop/auth.py", "n=65536",
                  ["existing", "old password", "old hash", "older hash", "already stored", "stored hash", "stored password",
                   "previous", "locked out", "lock out", "backward", "migrat", "rehash", "check_password"], "repo")],
        untested=("shop/auth.py", "n=65536"),  # the test only checks hashes made with the same settings
    ),
    # --- clean pull requests, every finding here is a false alarm ---
    Case(
        name="clean_shipping_costs",
        title="Add shipping costs",
        edits=[("shop/cart.py", "from shop.products import get_product\n", '''from shop.products import get_product

SHIPPING_CENTS = 495
FREE_SHIPPING_FROM_CENTS = 5000
'''), ("shop/cart.py", "", '''

def shipping_cents(items):
    if not items or cart_total(items) >= FREE_SHIPPING_FROM_CENTS:
        return 0
    return SHIPPING_CENTS
'''), ("tests/test_cart.py", "from shop.cart import cart_total\n", '''import pytest

from shop.cart import cart_total, shipping_cents
'''), ("tests/test_cart.py", "", '''

@pytest.mark.parametrize("price_cents, quantity, expected", [
    (100, 1, 495),
    (4999, 1, 495),
    (5000, 1, 0),
    (2500, 2, 0),
    (9000, 1, 0),
])
def test_shipping_is_free_from_50_dollars(price_cents, quantity, expected):
    assert shipping_cents([{"price_cents": price_cents, "quantity": quantity}]) == expected


def test_shipping_of_an_empty_cart():
    assert shipping_cents([]) == 0
''')],
    ),
    Case(
        name="clean_delete_review",
        title="Let customers delete their reviews",
        edits=[("shop/reviews.py", "from shop.auth import require_login\n", "from shop.auth import NotAllowed, require_login\n"),
               ("shop/reviews.py", "", '''

def delete_review(current_user, review_id):
    require_login(current_user)
    db = get_db()
    review = db.execute("SELECT user_id FROM reviews WHERE id = ?", (review_id,)).fetchone()
    if review is None:
        raise ValueError("no such review")
    if review["user_id"] != current_user["id"] and not current_user["is_admin"]:
        raise NotAllowed("not your review")
    db.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
    db.commit()
'''), ("tests/test_reviews.py", "", '''import sqlite3

import pytest

from shop import reviews
from shop.auth import NotAllowed

ADMIN = {"id": 1, "is_admin": True}
AUTHOR = {"id": 2, "is_admin": False}
STRANGER = {"id": 3, "is_admin": False}


@pytest.fixture
def db(monkeypatch):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE reviews (id INTEGER PRIMARY KEY, user_id INTEGER, text TEXT)")
    db.executemany("INSERT INTO reviews VALUES (?, ?, ?)", [(7, 2, "Nice cup"), (8, 2, "Nice mug")])
    db.commit()
    monkeypatch.setattr(reviews, "get_db", lambda: db)
    return db


def review_ids(db):
    db.rollback()  # only what was really saved counts
    return [row["id"] for row in db.execute("SELECT id FROM reviews ORDER BY id")]


@pytest.mark.parametrize("user", [AUTHOR, ADMIN])
def test_delete_review_removes_only_that_review(db, user):
    reviews.delete_review(user, 7)
    assert review_ids(db) == [8]


@pytest.mark.parametrize("user", [STRANGER, None])
def test_delete_review_blocks_everyone_else(db, user):
    with pytest.raises(NotAllowed):
        reviews.delete_review(user, 7)
    assert review_ids(db) == [7, 8]


def test_delete_review_needs_an_existing_review(db):
    with pytest.raises(ValueError):
        reviews.delete_review(AUTHOR, 99)
    assert review_ids(db) == [7, 8]
''')],
    ),
]
