import hashlib
import hmac
import os


class NotAllowed(Exception):
    pass


def require_login(user):
    if user is None:
        raise NotAllowed("please sign in")


def require_admin(user):
    require_login(user)
    if not user["is_admin"]:
        raise NotAllowed("admins only")


def hash_password(password, salt=None):
    salt = salt or os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return salt.hex() + ":" + digest.hex()


def check_password(password, stored):
    salt = bytes.fromhex(stored.split(":")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)
