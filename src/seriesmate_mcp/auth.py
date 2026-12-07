import hashlib
import hmac
import time
from collections import defaultdict, deque
from contextvars import ContextVar
from dataclasses import dataclass

import anyio
import jwt
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from starlette.responses import JSONResponse

from .errors import DomainError
from .settings import Settings


@dataclass(frozen=True)
class AuthContext:
    user_id: str
    scopes: frozenset[str]
    demo: bool = False

    def require(self, scope: str):
        if scope not in self.scopes:
            raise DomainError("forbidden", f"This action requires the {scope} scope")


http_identity: ContextVar[AuthContext | None] = ContextVar("http_identity", default=None)


def resolve_key(token: str, mappings: dict) -> AuthContext:
    for expected, identity in mappings.items():
        if hmac.compare_digest(token.encode(), expected.encode()):
            return AuthContext(identity["user_id"], frozenset(identity["scopes"]))
    raise DomainError("unauthorized", "A valid bearer token is required")


def current_identity(settings: Settings) -> AuthContext:
    if settings.transport == "stdio":
        return AuthContext(settings.local_user, settings.local_scopes)
    if settings.http_auth == "demo":
        return AuthContext("public-demo", frozenset({"read"}), demo=True)
    if settings.http_auth == "oauth":
        token = get_access_token()
        if token is None or not token.subject:
            raise DomainError("unauthorized", "A verified OAuth access token is required")
        return AuthContext(token.subject, frozenset(token.scopes))
    identity = http_identity.get()
    if identity is None:
        raise DomainError("unauthorized", "A valid bearer token is required")
    return identity


class RateLimiter:
    """Sliding window per user. Single-process only; shared limit across rotated keys."""

    def __init__(self, limit: int, clock=time.monotonic):
        self.limit, self.clock = limit, clock
        self.events: dict[str, deque] = defaultdict(deque)

    def check(self, identity: AuthContext):
        now = self.clock()
        # Remove expired users as well as events so unbounded identities cannot grow memory forever.
        for user in list(self.events):
            events = self.events[user]
            while events and events[0] <= now - 60:
                events.popleft()
            if not events:
                del self.events[user]
        events = self.events[identity.user_id]
        if len(events) >= self.limit:
            raise DomainError(
                "rate_limited", "Tool-call limit reached; retry after 60 seconds", True
            )
        events.append(now)


class BearerMiddleware:
    def __init__(self, app, settings: Settings):
        self.app, self.settings = app, settings

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/mcp":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode("latin-1")
        try:
            scheme, _, token = authorization.partition(" ")
            if scheme.lower() != "bearer" or not token:
                raise DomainError("unauthorized", "A valid bearer token is required")
            identity = resolve_key(token, self.settings.api_keys)
        except DomainError as exc:
            response = JSONResponse(
                {"ok": False, "error_code": exc.code, "message": exc.message, "retryable": False},
                status_code=401,
                headers={"WWW-Authenticate": 'Bearer realm="seriesmate"'},
            )
            return await response(scope, receive, send)
        marker = http_identity.set(identity)
        try:
            await self.app(scope, receive, send)
        finally:
            http_identity.reset(marker)


class OAuthVerifier:
    """Resource server only. The external provider owns consent, PKCE and token issuance."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.jwks = jwt.PyJWKClient(settings.oauth_jwks_url, cache_keys=True, timeout=2)

    def _verify(self, token: str) -> AccessToken | None:
        try:
            key = self.jwks.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                issuer=self.settings.oauth_issuer,
                audience=self.settings.oauth_audience,
                options={"require": ["exp", "iss", "aud", "sub", "iat"]},
            )
            sub = claims["sub"]
            if not isinstance(sub, str) or not sub:
                return None
            scope = claims.get("scope", "")
            if not isinstance(scope, str):
                return None
            scopes = set(scope.split()) & {"read", "write"}
            # Namespace unmapped external identities; never assume sub is a local library user ID.
            opaque = (
                "oauth:"
                + hashlib.sha256((self.settings.oauth_issuer + "\0" + sub).encode()).hexdigest()
            )
            user = self.settings.subject_users.get(sub, opaque)
            return AccessToken(
                token=token,
                client_id=str(claims.get("client_id", "oauth-client")),
                subject=user,
                scopes=sorted(scopes),
                expires_at=claims["exp"],
                resource=self.settings.public_url,
            )
        except (jwt.PyJWTError, ValueError, TypeError, KeyError):
            return None

    async def verify_token(self, token: str) -> AccessToken | None:
        return await anyio.to_thread.run_sync(self._verify, token)
