import logging
import sqlite3

import anyio
from pydantic import ValidationError

from .auth import AuthContext, RateLimiter
from .db import Catalog
from .errors import DomainError
from .prefs import Preferences
from .schemas import (
    CollectionInput,
    CollectionItem,
    FeedbackInput,
    SearchInput,
    SimilarInput,
    SimilarTitle,
    TitleCard,
    TitleInput,
    ToolResult,
)
from .tmdb import TMDB

logger = logging.getLogger(__name__)
MOOD_TAGS = {
    "hafif": {"light", "comedy"},
    "gerilimli": {"tense", "thriller", "crime", "mystery"},
    "huzunlu": {"melancholy", "drama"},
    "umutlu": {"hopeful"},
    "akil_oyunu": {"puzzle", "mystery", "science-fiction"},
    "rahatlatici": {"comfort"},
    "aile": {"family"},
}
INPUTS = {
    "search_titles": SearchInput,
    "get_title": TitleInput,
    "get_user_collection": CollectionInput,
    "get_similar_titles": SimilarInput,
    "log_feedback": FeedbackInput,
}


def card(title) -> TitleCard:
    return TitleCard.model_validate(title.model_dump(include=set(TitleCard.model_fields)))


def matches(title, value: SearchInput) -> bool:
    terms = set(title.tags) | set(title.genres)
    if value.query.strip().casefold() not in title.name.casefold():
        return False
    if value.kind is not None and title.kind != value.kind:
        return False
    if not {g.casefold() for g in value.genres} <= set(title.genres):
        return False
    if value.year_min is not None and title.year < value.year_min:
        return False
    if value.year_max is not None and title.year > value.year_max:
        return False
    if value.max_runtime is not None and (
        title.runtime is None or title.runtime > value.max_runtime
    ):
        return False
    if value.mood == "kisa":
        if title.runtime is None or title.runtime > (30 if title.kind == "series" else 100):
            return False
    elif value.mood and not terms & MOOD_TAGS[value.mood]:
        return False
    return True


class Tools:
    def __init__(
        self, catalog: Catalog, prefs: Preferences, rate_limit=30, upstream: TMDB | None = None
    ):
        self.catalog, self.prefs, self.upstream = catalog, prefs, upstream
        self.limiter = RateLimiter(rate_limit)

    async def detail(self, title_id):
        if title_id.startswith("tmdb:"):
            if self.upstream is None:
                raise DomainError("invalid_input", "TMDB catalogue mode is not enabled")
            return await self.upstream.get(title_id)
        return await anyio.to_thread.run_sync(self.catalog.get, title_id)

    async def invoke(self, name: str, arguments: dict, identity: AuthContext, *, remote=False):
        try:
            if remote:
                self.limiter.check(identity)
            if name not in INPUTS:
                raise DomainError("not_found", "Unknown tool")
            identity.require("write" if name == "log_feedback" else "read")
            value = INPUTS[name].model_validate(arguments)
            if name == "get_title":
                return ToolResult(ok=True, title=await self.detail(value.title_id))
            if name == "log_feedback":
                if identity.demo:
                    raise DomainError("forbidden", "Public demo does not store personal feedback")
                await self.detail(value.title_id)
                feedback_id, deduplicated = await anyio.to_thread.run_sync(
                    self.prefs.log, identity.user_id, value
                )
                return ToolResult(ok=True, feedback_id=feedback_id, deduplicated=deduplicated)
            if name == "get_user_collection":
                if identity.demo:
                    raise DomainError("forbidden", "Public demo does not expose a user library")
                rows = await anyio.to_thread.run_sync(
                    self.catalog.collection, identity.user_id, value.status, value.limit
                )
                items = [
                    CollectionItem(
                        title=card(self.catalog.detail(r)), status=r["status"], rating=r["rating"]
                    )
                    for r in rows
                ]
                recent = await anyio.to_thread.run_sync(self.prefs.recent, identity.user_id)
                return ToolResult(ok=True, items=items, feedback=recent)
            excluded = (
                set()
                if identity.demo
                else await anyio.to_thread.run_sync(self.prefs.excluded, identity.user_id)
            )
            # Library watching/completed titles are excluded before the limit is applied.
            if not identity.demo:
                seen = await anyio.to_thread.run_sync(
                    self.catalog.query,
                    "SELECT title_id FROM collection WHERE user_id=? AND status IN "
                    "('watching','completed')",
                    (identity.user_id,),
                )
                excluded.update(r["title_id"] for r in seen)
            if name == "search_titles":
                titles = (
                    await self.upstream.candidates(value)
                    if self.upstream
                    else (await anyio.to_thread.run_sync(self.catalog.titles))
                )
                items = [card(t) for t in titles if t.id not in excluded and matches(t, value)]
                return ToolResult(ok=True, items=items[: value.limit], total=len(items))
            target = await self.detail(value.title_id)
            candidates = (
                await self.upstream.candidates(SearchInput(kind=target.kind))
                if target.source == "tmdb"
                else await anyio.to_thread.run_sync(self.catalog.titles)
            )
            ranked = []
            for other in candidates:
                if other.id == target.id or other.id in excluded:
                    continue
                genres = sorted(set(other.genres) & set(target.genres))
                tags = sorted(set(other.tags) & set(target.tags))
                if not genres and not tags:
                    continue
                score = 3 * len(genres) + 2 * len(tags)
                reasons = [f"genre:{g}" for g in genres] + [f"tag:{t}" for t in tags]
                if abs(other.year - target.year) <= 5:
                    score += 1
                    reasons.append("released_within_5_years")
                ranked.append(SimilarTitle(title=card(other), score=score, reasons=reasons))
            ranked.sort(key=lambda r: (-r.score, r.title.id))
            return ToolResult(ok=True, items=ranked[: value.limit], total=len(ranked))
        except ValidationError:
            return ToolResult(
                ok=False, error_code="invalid_input", message="Arguments violate tool schema"
            )
        except DomainError as exc:
            return ToolResult(
                ok=False, error_code=exc.code, message=exc.message, retryable=exc.retryable
            )
        except sqlite3.Error:
            return ToolResult(
                ok=False,
                error_code="upstream_error",
                message="Preference store unavailable",
                retryable=True,
            )
        except Exception:
            # Do not log arguments, tokens, user notes or upstream request URLs.
            logger.error("Tool execution failed: %s", name)
            return ToolResult(
                ok=False, error_code="upstream_error", message="Tool execution failed"
            )
