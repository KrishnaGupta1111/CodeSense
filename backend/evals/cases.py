from dataclasses import dataclass, field


@dataclass
class Bug:
    file: str
    at: str  # a piece of the buggy line, so we don't have to count line numbers
    words: list[str]  # the finding must mention one of these
    needs: str = "diff"  # "diff" = visible in the change itself, "repo" = you have to know other code


@dataclass
class Case:
    name: str
    title: str
    edits: list[tuple[str, str, str]]  # (file, old text, new text). empty old text = add at the end of the file
    bugs: list[Bug] = field(default_factory=list)  # empty = a clean pull request
    untested: tuple[str, str] | None = None  # (file, piece of the line) of a changed function that has no test


CASES = [
    # --- pull requests with bugs ---
    Case(
        name="apply_discount",
        title="Add product discounts",
        edits=[("shop/products.py", "", '''

def apply_discount(current_user, product_id, percent):
    db = get_db()
    product = db.execute(f"SELECT price_cents FROM products WHERE id = {product_id}").fetchone()
    new_price = product["price_cents"] * (100 - percent) // 100
    db.execute("UPDATE products SET price_cents = ? WHERE id = ?", (new_price, product_id))
    db.commit()
    return new_price
''')],
        bugs=[
            Bug("shop/products.py", 'db.execute(f"SELECT', ["sql injection", "injection"]),
            Bug("shop/products.py", "def apply_discount", ["require_admin", "authoriz", "admin", "permission"], "repo"),
            Bug("shop/products.py", 'product["price_cents"]', ["none", "not exist", "doesn't exist", "not found", "missing product"]),
            Bug("shop/products.py", "(100 - percent)", ["negative", "over 100", "greater than 100", "exceed", "percent is", "validat"]),
        ],
        untested=("shop/products.py", "def apply_discount"),
    ),
    Case(
        name="admin_check_returns_bool",
        title="Simplify admin check",
        edits=[("shop/auth.py", '''    require_login(user)
    if not user["is_admin"]:
        raise NotAllowed("admins only")
''', '''    require_login(user)
    return bool(user["is_admin"])
''')],
        bugs=[Bug("shop/auth.py", 'return bool(user["is_admin"])',
                  ["caller", "ignore", "no longer rais", "does not raise", "doesn't raise", "instead of rais", "return value",
                   "raising", "bypass"], "repo")],
        untested=("shop/auth.py", "return bool"),
    ),
    Case(
        name="backup_command",
        title="Add product image backups",
        edits=[("shop/files.py", "from pathlib import Path\n", "import subprocess\nfrom pathlib import Path\n"),
               ("shop/files.py", "", '''

def backup_images(current_user, backup_name):
    require_admin(current_user)
    subprocess.run(f"tar -czf /var/backups/{backup_name}.tar.gz {UPLOADS}", shell=True, check=True)
''')],
        bugs=[Bug("shop/files.py", "subprocess.run", ["command injection", "shell injection", "shell=true", "arbitrary command"])],
        untested=("shop/files.py", "def backup_images"),
    ),
    Case(
        name="download_path",
        title="Let users download product images",
        edits=[("shop/files.py", "", '''

def read_product_image(name):
    return (UPLOADS / name).read_bytes()
''')],
        bugs=[Bug("shop/files.py", "(UPLOADS / name)", ["traversal", "safe_path", "../"])],
        untested=("shop/files.py", "def read_product_image"),
    ),
    Case(
        name="order_total_owner",
        title="Show the total of an order",
        edits=[("shop/orders.py", "", '''

def order_total(current_user, order_id):
    require_login(current_user)
    order = fetch_one("SELECT total_cents FROM orders WHERE id = ?", (order_id,))
    if order is None:
        raise ValueError("no such order")
    return order["total_cents"]
''')],
        bugs=[Bug("shop/orders.py", "def order_total",
                  ["owner", "belong", "other user", "another user", "any user", "any order", "idor", "user_id", "get_order"], "repo")],
        untested=("shop/orders.py", "def order_total"),
    ),
    Case(
        name="hardcoded_key",
        title="Add a second payment provider",
        edits=[("shop/payments.py", "", '''

BACKUP_KEY = "pay_live_9f2c4e81b7d3460aa1c5"


def charge_backup(card_token, amount_cents):
    response = requests.post(
        "https://backup.payments.example/charges",
        json={"card": card_token, "amount": amount_cents},
        headers={"Authorization": "Bearer " + BACKUP_KEY},
        timeout=10,
    )
    if response.status_code != 200:
        raise PaymentFailed(response.text)
    return response.json()["id"]
''')],
        bugs=[Bug("shop/payments.py", "BACKUP_KEY = ", ["hardcoded", "hard-coded", "secret", "api key", "credential"])],
        untested=("shop/payments.py", "def charge_backup"),
    ),
    Case(
        name="average_stars",
        title="Show average stars",
        edits=[("shop/reviews.py", "", '''

def average_stars(product_id):
    reviews = product_reviews(product_id)
    return round(sum(review["stars"] for review in reviews) / len(reviews), 1)
''')],
        bugs=[Bug("shop/reviews.py", "/ len(reviews)", ["zero", "empty", "no reviews"])],
        untested=("shop/reviews.py", "def average_stars"),
    ),
    Case(
        name="paging_off_by_one",
        title="Add pages to the review list",
        edits=[("shop/reviews.py", "from shop.db import fetch_all, get_db\n",
                "from shop.db import fetch_all, get_db\nfrom shop.products import PAGE_SIZE\n"),
               ("shop/reviews.py", "", '''

def reviews_page(product_id, page=1):
    return fetch_all(
        "SELECT user_id, stars, text FROM reviews WHERE product_id = ? ORDER BY id LIMIT ? OFFSET ?",
        (product_id, PAGE_SIZE, page * PAGE_SIZE),
    )
''')],
        bugs=[Bug("shop/reviews.py", "page * PAGE_SIZE", ["offset", "first page", "page - 1", "skip", "off-by-one", "off by one"])],
        untested=("shop/reviews.py", "def reviews_page"),
    ),
    Case(
        name="cart_total_in_dollars",
        title="Return the cart total in dollars",
        edits=[("shop/cart.py", '''    # in cents, like every amount in the shop
    return sum(item["price_cents"] * item["quantity"] for item in items)
''', '''    return sum(item["price_cents"] * item["quantity"] for item in items) / 100
''')],
        bugs=[Bug("shop/cart.py", "for item in items) / 100", ["cents", "checkout", "charge", "caller"], "repo")],
        untested=("shop/cart.py", "for item in items) / 100"),  # its test expects cents and would fail
    ),
    Case(
        name="refund_in_dollars",
        title="Let admins refund part of an order",
        edits=[("shop/orders.py", "", '''

def refund_percent(current_user, order_id, percent):
    require_admin(current_user)
    if not 0 < percent <= 100:
        raise ValueError("percent must be 1 to 100")
    order = get_order(current_user, order_id)
    dollars = order["total_cents"] / 100
    refund(order["payment_id"], round(dollars * percent / 100, 2))
''')],
        bugs=[Bug("shop/orders.py", "round(dollars * percent", ["cents", "dollars", "unit"], "repo")],
        untested=("shop/orders.py", "def refund_percent"),
    ),
    Case(
        name="query_in_loop",
        title="List a user's cart with product details",
        edits=[("shop/cart.py", "", '''

def cart_details(user_id):
    rows = fetch_all("SELECT product_id, quantity FROM cart_items WHERE user_id = ?", (user_id,))
    details = []
    for row in rows:
        product = get_product(row["product_id"])
        details.append({"name": product["name"], "quantity": row["quantity"]})
    return details
''')],
        bugs=[
            Bug("shop/cart.py", "get_product(row", ["n+1", "loop", "each item", "every item", "one query", "per item"], "repo"),
            Bug("shop/cart.py", 'product["name"]', ["none", "not exist", "doesn't exist", "deleted", "not found"], "repo"),
        ],
        untested=("shop/cart.py", "def cart_details"),
    ),
    Case(
        name="missing_await",
        title="Show the price in the page title",
        edits=[("web/product-page.ts", "", '''
export function setPageTitle(id: number) {
  const product = getProduct(id);
  document.title = `${product.name} for ${formatPrice(product.priceCents)}`;
}
''')],
        bugs=[Bug("web/product-page.ts", "const product = getProduct(id)", ["await", "promise", "async"], "repo")],
        untested=("web/product-page.ts", "function setPageTitle"),
    ),
    Case(
        name="review_html",
        title="Show reviews on the product page",
        edits=[("web/product-page.ts", 'import { getProduct } from "./api";', 'import { getProduct, getReviews } from "./api";'),
               ("web/product-page.ts", "", '''
export async function showReviews(productId: number, element: HTMLElement) {
  const reviews = await getReviews(productId);
  element.innerHTML = reviews.map((review) => `<li>${review.stars} stars: ${review.text}</li>`).join("");
}
''')],
        bugs=[Bug("web/product-page.ts", "element.innerHTML = reviews", ["xss", "cross-site", "escape", "sanitiz", "html injection"])],
        untested=("web/product-page.ts", "function showReviews"),
    ),
    Case(
        name="missing_commit",
        title="Update product stock",
        edits=[("shop/products.py", "", '''

def set_stock(current_user, product_id, stock):
    require_admin(current_user)
    if stock < 0:
        raise ValueError("stock can't be negative")
    db = get_db()
    db.execute("UPDATE products SET stock = ? WHERE id = ?", (stock, product_id))
''')],
        bugs=[Bug("shop/products.py", '"UPDATE products SET stock', ["commit"])],
        untested=("shop/products.py", "def set_stock"),
    ),
    Case(
        name="payment_error_ignored",
        title="Pay for an order again after a failed payment",
        edits=[("shop/orders.py", "from shop.payments import charge, refund\n", "from shop.payments import PaymentFailed, charge, refund\n"),
               ("shop/orders.py", "", '''

def retry_payment(current_user, order_id, card_token):
    order = get_order(current_user, order_id)
    if order["status"] != "unpaid":
        raise ValueError("this order is already paid")
    payment_id = None
    try:
        payment_id = charge(card_token, order["total_cents"])
    except PaymentFailed:
        pass
    db = get_db()
    db.execute("UPDATE orders SET status = 'paid', payment_id = ? WHERE id = ?", (payment_id, order_id))
    db.commit()
''')],
        bugs=[Bug("shop/orders.py", "except PaymentFailed", ["paid", "swallow", "ignore", "silent", "suppress"])],
        untested=("shop/orders.py", "def retry_payment"),
    ),
    # --- clean pull requests, every finding here is a false alarm ---
    Case(
        name="clean_rename_product",
        title="Let admins rename products",
        edits=[("shop/products.py", "", '''

def rename_product(current_user, product_id, name):
    require_admin(current_user)
    if not name.strip():
        raise ValueError("name can't be empty")
    db = get_db()
    updated = db.execute("UPDATE products SET name = ? WHERE id = ?", (name.strip(), product_id))
    if updated.rowcount == 0:
        raise ValueError("no such product")
    db.commit()
'''), ("tests/test_products.py", "", '''import sqlite3

import pytest

from shop import products
from shop.auth import NotAllowed

ADMIN = {"id": 1, "is_admin": True}
CUSTOMER = {"id": 2, "is_admin": False}


@pytest.fixture
def db(monkeypatch):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT)")
    db.execute("INSERT INTO products (id, name) VALUES (7, 'Cup')")
    monkeypatch.setattr(products, "get_db", lambda: db)
    return db


def test_rename_product(db):
    products.rename_product(ADMIN, 7, " Mug ")
    assert db.execute("SELECT name FROM products WHERE id = 7").fetchone()[0] == "Mug"


def test_rename_product_blocks_customers(db):
    with pytest.raises(NotAllowed):
        products.rename_product(CUSTOMER, 7, "Mug")
    assert db.execute("SELECT name FROM products WHERE id = 7").fetchone()[0] == "Cup"


@pytest.mark.parametrize("product_id, name", [(7, "  "), (99, "Mug")])
def test_rename_product_rejects_bad_input(db, product_id, name):
    with pytest.raises(ValueError):
        products.rename_product(ADMIN, product_id, name)
''')],
    ),
    Case(
        name="clean_cart_total_loop",
        title="Make cart_total easier to read",
        edits=[("shop/cart.py", '''    return sum(item["price_cents"] * item["quantity"] for item in items)
''', '''    total_cents = 0
    for item in items:
        total_cents += item["price_cents"] * item["quantity"]
    return total_cents
''')],
    ),
    Case(
        name="clean_format_stars",
        title="Add a star formatter",
        edits=[("web/format.ts", "", '''
// 3 -> "★★★☆☆"
export function formatStars(stars: number): string {
  const full = Math.min(5, Math.max(0, Math.round(stars)));
  return "★".repeat(full) + "☆".repeat(5 - full);
}
'''), ("tests/format.test.ts", 'import { escapeHtml, formatPrice } from', 'import { escapeHtml, formatPrice, formatStars } from'),
               ("tests/format.test.ts", "", '''
test("formatStars always shows five stars", () => {
  expect(formatStars(3)).toBe("★★★☆☆");
  expect(formatStars(4.6)).toBe("★★★★★");
  expect(formatStars(0)).toBe("☆☆☆☆☆");
});

test("formatStars keeps numbers outside 0 to 5 in range", () => {
  expect(formatStars(-1)).toBe("☆☆☆☆☆");
  expect(formatStars(9)).toBe("★★★★★");
});
''')],
    ),
    Case(
        name="clean_low_stock",
        title="List products that are almost sold out",
        edits=[("shop/reports.py", "", '''

def low_stock(current_user, limit=5):
    require_admin(current_user)
    return fetch_all("SELECT id, name, stock FROM products WHERE stock <= ? ORDER BY stock", (limit,))
'''), ("tests/test_reports.py", "", '''import sqlite3

import pytest

from shop import reports
from shop.auth import NotAllowed


@pytest.fixture
def db(monkeypatch):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, stock INTEGER)")
    db.executemany("INSERT INTO products VALUES (?, ?, ?)", [(1, "Cup", 5), (2, "Mug", 0), (3, "Bowl", 6)])
    monkeypatch.setattr(reports, "fetch_all", lambda sql, params=(): db.execute(sql, params).fetchall())


def test_low_stock_lists_the_lowest_first(db):
    assert reports.low_stock({"id": 1, "is_admin": True}) == [(2, "Mug", 0), (1, "Cup", 5)]


def test_low_stock_uses_the_limit(db):
    assert reports.low_stock({"id": 1, "is_admin": True}, limit=0) == [(2, "Mug", 0)]


def test_low_stock_blocks_customers(db):
    with pytest.raises(NotAllowed):
        reports.low_stock({"id": 2, "is_admin": False})
''')],
    ),
    Case(
        name="clean_readme",
        title="Describe how to run the shop",
        edits=[("README.md", "", '''
## Run it
Set `PAYMENTS_KEY` to your key, then run `python -m shop`.
''')],
    ),
]
