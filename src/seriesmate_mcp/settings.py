import json
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    mode: str = "seed"
    transport: str = "stdio"
    data_dir: Path = field(default_factory=lambda: Path.home() / ".seriesmate")
    db_path: Path | None = None
    prefs_path: Path | None = None
    local_user: str = "u_demo_1"
    local_scopes: frozenset[str] = frozenset({"read", "write"})
    host: str = "127.0.0.1"
    port: int = 8000
    http_auth: str = "bearer"
    api_keys: dict = field(default_factory=dict, repr=False)
    timeout_ms: int = 2000
    rate_limit: int = 30
    tmdb_api_key: str = field(default="", repr=False)
    oauth_issuer: str = ""
    oauth_jwks_url: str = ""
    oauth_audience: str = ""
    public_url: str = ""
    subject_users: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        if self.catalog_path.resolve() == self.feedback_path.resolve():
            raise ValueError("Catalogue and preferences must use different database files")
        if self.mode not in {"seed", "snapshot", "tmdb"}:
            raise ValueError("SERIESMATE_MODE must be seed, snapshot or tmdb")
        if self.transport not in {"stdio", "streamable-http"}:
            raise ValueError("Unsupported transport")
        if self.http_auth not in {"demo", "bearer", "oauth"}:
            raise ValueError("Unsupported HTTP authentication mode")
        if not 1 <= self.port <= 65535 or not 1 <= self.timeout_ms <= 30000:
            raise ValueError("Invalid port or query timeout")
        if not 1 <= self.rate_limit <= 10000:
            raise ValueError("Invalid rate limit")
        if not self.local_user or not self.local_scopes <= {"read", "write"}:
            raise ValueError("Invalid local identity or scopes")
        if self.mode == "snapshot" and self.db_path is None:
            raise ValueError("Snapshot mode requires SERIESMATE_DB")
        if self.mode == "tmdb" and not self.tmdb_api_key:
            raise ValueError("TMDB mode requires TMDB_API_KEY")
        for key, identity in self.api_keys.items():
            if (
                not key
                or not isinstance(identity, dict)
                or not isinstance(identity.get("user_id"), str)
                or not identity["user_id"]
                or not isinstance(identity.get("scopes"), list)
                or not set(identity["scopes"]) <= {"read", "write"}
            ):
                raise ValueError("Invalid API key mapping")
        if self.transport == "streamable-http":
            if self.http_auth == "demo" and (self.mode != "seed" or self.db_path is not None):
                raise ValueError("Anonymous HTTP demo requires the bundled seed catalogue")
            if self.http_auth == "bearer" and not self.api_keys:
                raise ValueError("HTTP bearer mode requires SERIESMATE_API_KEYS")
            if self.http_auth == "oauth" and not all(
                v.startswith("https://")
                for v in (
                    self.oauth_issuer,
                    self.oauth_jwks_url,
                    self.oauth_audience,
                    self.public_url,
                )
            ):
                raise ValueError(
                    "OAuth requires HTTPS issuer, JWKS, audience and public resource URL"
                )

    @property
    def catalog_path(self) -> Path:
        return self.db_path or self.data_dir / "seed.db"

    @property
    def feedback_path(self) -> Path:
        return self.prefs_path or self.data_dir / "prefs.db"

    @classmethod
    def from_env(cls):
        def path(key):
            return Path(os.environ[key]).expanduser().absolute() if os.getenv(key) else None

        return cls(
            mode=os.getenv("SERIESMATE_MODE", "seed"),
            transport=os.getenv("SERIESMATE_TRANSPORT", "stdio"),
            data_dir=path("SERIESMATE_DATA_DIR") or Path.home() / ".seriesmate",
            db_path=path("SERIESMATE_DB"),
            prefs_path=path("SERIESMATE_PREFS_DB"),
            local_user=os.getenv("SERIESMATE_LOCAL_USER", "u_demo_1"),
            local_scopes=frozenset(os.getenv("SERIESMATE_LOCAL_SCOPES", "read,write").split(",")),
            host=os.getenv("SERIESMATE_HOST", "127.0.0.1"),
            port=int(os.getenv("SERIESMATE_PORT", "8000")),
            http_auth=os.getenv("SERIESMATE_HTTP_AUTH", "bearer"),
            api_keys=json.loads(os.getenv("SERIESMATE_API_KEYS", "{}")),
            timeout_ms=int(os.getenv("SERIESMATE_TIMEOUT_MS", "2000")),
            rate_limit=int(os.getenv("SERIESMATE_RATE_LIMIT", "30")),
            tmdb_api_key=os.getenv("TMDB_API_KEY", ""),
            oauth_issuer=os.getenv("SERIESMATE_OAUTH_ISSUER", ""),
            oauth_jwks_url=os.getenv("SERIESMATE_OAUTH_JWKS_URL", ""),
            oauth_audience=os.getenv("SERIESMATE_OAUTH_AUDIENCE", ""),
            public_url=os.getenv("SERIESMATE_PUBLIC_URL", ""),
            subject_users=json.loads(os.getenv("SERIESMATE_SUBJECT_USERS", "{}")),
        )
