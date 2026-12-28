import pytest

from shop.auth import NotAllowed, check_password, hash_password, require_admin


def test_require_admin_blocks_normal_users():
    with pytest.raises(NotAllowed):
        require_admin({"id": 1, "is_admin": False})


def test_check_password():
    stored = hash_password("secret")
    assert check_password("secret", stored)
    assert not check_password("wrong", stored)
