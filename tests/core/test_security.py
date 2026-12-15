import re

from app.core.security import hash_pin, hash_token, new_device_token, verify_pin


def test_verify_pin_roundtrip():
    h = hash_pin("246810")
    assert h != "246810"
    assert verify_pin("246810", h) is True
    assert verify_pin("000000", h) is False


def test_verify_pin_garbage_hash_is_false():
    assert verify_pin("246810", "not-a-hash") is False


def test_hash_token_deterministic_hex64():
    assert hash_token("abc") == hash_token("abc")
    assert re.fullmatch(r"[0-9a-f]{64}", hash_token("abc"))
    assert hash_token("abc") != hash_token("abd")


def test_new_device_token_unique_and_long():
    a, b = new_device_token(), new_device_token()
    assert a != b and len(a) >= 43
