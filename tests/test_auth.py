import pytest

from seriesmate_mcp.auth import AuthContext, RateLimiter, resolve_key
from seriesmate_mcp.errors import DomainError
from seriesmate_mcp.settings import Settings


async def test_read_scope_cannot_write(service):
    read = AuthContext("u_demo_1", frozenset({"read"}))
    result = await service.invoke(
        "log_feedback", {"title_id": "seed:003", "verdict": "accepted"}, read
    )
    assert not result.ok and result.error_code == "forbidden"
    assert service.prefs.recent("u_demo_1") == []


def test_key_resolution_and_invalid_key():
    mapping = {"secret-test-key": {"user_id": "u_demo_2", "scopes": ["read"]}}
    assert resolve_key("secret-test-key", mapping).user_id == "u_demo_2"
    with pytest.raises(DomainError, match="valid bearer") as error:
        resolve_key("wrong", mapping)
    assert error.value.code == "unauthorized"


def test_rate_limit_window_and_user_isolation():
    now = [0.0]
    limiter = RateLimiter(2, clock=lambda: now[0])
    one = AuthContext("one", frozenset({"read"}))
    two = AuthContext("two", frozenset({"read"}))
    limiter.check(one)
    limiter.check(one)
    limiter.check(two)
    with pytest.raises(DomainError) as error:
        limiter.check(one)
    assert error.value.code == "rate_limited"
    now[0] = 61
    limiter.check(one)
    assert "two" not in limiter.events


async def test_public_demo_never_reads_or_writes_personal_data(service):
    demo = AuthContext("public-demo", frozenset({"read"}), demo=True)
    result = await service.invoke("get_user_collection", {}, demo)
    assert result.error_code == "forbidden"
    result = await service.invoke(
        "log_feedback", {"title_id": "seed:003", "verdict": "accepted"}, demo
    )
    assert result.error_code == "forbidden"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"transport": "streamable-http"},
        {"transport": "streamable-http", "http_auth": "demo", "mode": "snapshot"},
        {"transport": "streamable-http", "http_auth": "oauth"},
        {"mode": "tmdb"},
        {"mode": "postgres_readonly"},
        {"local_scopes": frozenset({"admin"})},
    ],
)
def test_fail_closed_configuration(kwargs):
    with pytest.raises(ValueError):
        Settings(**kwargs)
