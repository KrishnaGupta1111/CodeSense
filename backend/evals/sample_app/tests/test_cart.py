from shop.cart import cart_total


def test_cart_total_adds_all_items():
    items = [{"price_cents": 500, "quantity": 2}, {"price_cents": 250, "quantity": 1}]
    assert cart_total(items) == 1250


def test_cart_total_of_an_empty_cart():
    assert cart_total([]) == 0
