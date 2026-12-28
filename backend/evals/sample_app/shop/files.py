from pathlib import Path

from shop.auth import require_admin
from shop.orders import get_order

INVOICES = Path("/var/shop/invoices")
UPLOADS = Path("/var/shop/uploads")


def safe_path(folder, name):
    # stops names like ../../etc/passwd
    path = (folder / name).resolve()
    if not path.is_relative_to(folder.resolve()):
        raise ValueError("invalid file name")
    return path


def read_invoice(current_user, order_id):
    order = get_order(current_user, order_id)
    return safe_path(INVOICES, f"{order['id']}.pdf").read_bytes()


def save_product_image(current_user, name, data):
    require_admin(current_user)
    safe_path(UPLOADS, name).write_bytes(data)
