"""Regression tests for real python-jose token decoding (no DB or mocks)."""
from datetime import timedelta

import pytest
from fastapi import HTTPException
from jose import jwt

from utils import jwt_utils as tokens


@pytest.mark.parametrize("decode,create,key_name", [
    (tokens.decode_access_token, tokens.create_access_token, "JWT_SECRET_KEY"),
    (tokens.decode_refresh_token, tokens.create_refresh_token, "REFRESH_SECRET_KEY"),
])
@pytest.mark.parametrize("kind", ["malformed", "wrong_signature", "expired", "wrong_type"])
def test_rejected_token_is_unauthorized(decode, create, key_name, kind):
    if kind == "malformed":
        token = "not-a-jwt"
    elif kind == "wrong_signature":
        token = jwt.encode({"sub": "regression", "type": "access" if key_name == "JWT_SECRET_KEY" else "refresh"},
                           getattr(tokens, key_name) + "-different", algorithm=tokens.ALGORITHM)
    elif kind == "expired":
        token = create({"sub": "regression"}, expires_delta=timedelta(seconds=-60))
    else:
        token = jwt.encode({"sub": "regression", "type": "unexpected"},
                           getattr(tokens, key_name), algorithm=tokens.ALGORITHM)
    with pytest.raises(HTTPException) as caught:
        decode(token)
    assert caught.value.status_code == 401


@pytest.mark.parametrize("decode,create", [
    (tokens.decode_access_token, tokens.create_access_token),
    (tokens.decode_refresh_token, tokens.create_refresh_token),
])
def test_valid_token_still_decodes(decode, create):
    assert decode(create({"sub": "regression"}))["sub"] == "regression"
