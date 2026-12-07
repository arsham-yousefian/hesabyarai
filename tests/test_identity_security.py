from uuid import uuid4
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password

def test_password_hash_roundtrip():
    raw = "Strong-Example-Password-123!"
    hashed = hash_password(raw)
    assert hashed != raw
    assert verify_password(raw, hashed)
    assert not verify_password("wrong-password", hashed)

def test_access_token_roundtrip():
    user_id = uuid4()
    token = create_access_token(user_id)
    assert decode_access_token(token) == user_id
