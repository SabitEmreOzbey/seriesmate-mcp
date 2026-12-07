import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from seriesmate_mcp.auth import OAuthVerifier
from seriesmate_mcp.settings import Settings


@pytest.fixture
def jwt_setup(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    settings = Settings(
        oauth_issuer="https://issuer.example/",
        oauth_jwks_url="https://issuer.example/jwks",
        oauth_audience="https://mcp.example/mcp",
        public_url="https://mcp.example/mcp",
        subject_users={"mapped-sub": "u_demo_2"},
    )
    verifier = OAuthVerifier(settings)
    monkeypatch.setattr(
        verifier.jwks,
        "get_signing_key_from_jwt",
        lambda token: SimpleNamespace(key=key.public_key()),
    )
    claims = {
        "iss": settings.oauth_issuer,
        "aud": settings.oauth_audience,
        "sub": "mapped-sub",
        "iat": int(time.time()),
        "exp": int(time.time()) + 300,
        "scope": "read write admin",
    }
    return verifier, key, claims


async def test_verified_subject_mapping_and_scope_allowlist(jwt_setup):
    verifier, key, claims = jwt_setup
    result = await verifier.verify_token(jwt.encode(claims, key, algorithm="RS256"))
    assert result.subject == "u_demo_2"
    assert result.scopes == ["read", "write"]
    claims["sub"] = (
        "u_demo_1"  # Must not gain access to a local user's library by name coincidence.
    )
    result = await verifier.verify_token(jwt.encode(claims, key, algorithm="RS256"))
    assert result.subject.startswith("oauth:") and result.subject != "u_demo_1"


@pytest.mark.parametrize(
    "changes",
    [
        {"aud": "wrong-resource"},
        {"iss": "https://evil.example/"},
        {"exp": 1},
        {"sub": ""},
        {"nbf": 9999999999},
        {"scope": ["read"]},
    ],
)
async def test_invalid_tokens_rejected(jwt_setup, changes):
    verifier, key, claims = jwt_setup
    token = jwt.encode({**claims, **changes}, key, algorithm="RS256")
    assert await verifier.verify_token(token) is None


async def test_bad_signature_and_missing_claim(jwt_setup):
    verifier, key, claims = jwt_setup
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    assert await verifier.verify_token(jwt.encode(claims, other, algorithm="RS256")) is None
    del claims["exp"]
    assert await verifier.verify_token(jwt.encode(claims, key, algorithm="RS256")) is None
