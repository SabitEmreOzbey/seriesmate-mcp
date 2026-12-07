"""Optional upstream catalogue adapter. No Seriesmate or TMDB account writes."""

import re

import httpx

from .errors import DomainError
from .schemas import SearchInput, TitleDetail

GENRES = {
    12: "adventure",
    14: "fantasy",
    16: "animation",
    18: "drama",
    27: "horror",
    28: "action",
    35: "comedy",
    36: "history",
    37: "western",
    53: "thriller",
    80: "crime",
    99: "documentary",
    878: "science-fiction",
    9648: "mystery",
    10402: "music",
    10749: "romance",
    10751: "family",
    10752: "war",
    10759: "adventure",
    10762: "family",
    10763: "news",
    10764: "reality",
    10765: "science-fiction",
    10766: "soap",
    10767: "talk",
    10768: "war",
}


class TMDB:
    def __init__(self, api_key: str, timeout_ms: int, transport=None):
        self.key, self.timeout, self.transport = api_key, timeout_ms / 1000, transport

    async def request(self, path: str, **params):
        try:
            async with httpx.AsyncClient(
                base_url="https://api.themoviedb.org/3/",
                timeout=self.timeout,
                transport=self.transport,
            ) as client:
                response = await client.get(
                    path, params={"api_key": self.key, "language": "tr-TR", **params}
                )
            if response.status_code == 404:
                raise DomainError("not_found", "Title was not found on TMDB")
            if response.status_code == 429:
                raise DomainError("rate_limited", "TMDB rate limit reached", True)
            response.raise_for_status()
            return response.json()
        except httpx.TimeoutException as exc:
            raise DomainError("timeout", "TMDB request timed out", True) from exc
        except (httpx.HTTPError, ValueError) as exc:
            # Never include a request URL: it contains the user's upstream API key.
            raise DomainError("upstream_error", "TMDB request failed", True) from exc

    @staticmethod
    def parse_id(title_id: str) -> tuple[str, int]:
        match = re.fullmatch(r"tmdb:(movie|tv):([1-9][0-9]{0,9})", title_id)
        if not match:
            raise DomainError("invalid_input", "Expected tmdb:movie:ID or tmdb:tv:ID")
        return match[1], int(match[2])

    async def get(self, title_id: str) -> TitleDetail:
        kind, number = self.parse_id(title_id)
        row = await self.request(f"{kind}/{number}")
        date = row.get("release_date" if kind == "movie" else "first_air_date") or ""
        runtimes = row.get("episode_run_time") or []
        return TitleDetail(
            id=title_id,
            name=row.get("title") or row.get("name") or "Untitled",
            kind="movie" if kind == "movie" else "series",
            year=int(date[:4]) if date[:4].isdigit() else 0,
            runtime=row.get("runtime") if kind == "movie" else (runtimes[0] if runtimes else None),
            genres=sorted({GENRES[g["id"]] for g in row.get("genres", []) if g["id"] in GENRES}),
            summary=(row.get("overview") or "")[:400],
            tags=[],
            seasons=row.get("number_of_seasons"),
            episodes=row.get("number_of_episodes"),
            source="tmdb",
        )

    async def candidates(self, value: SearchInput) -> list[TitleDetail]:
        kinds = (
            ["movie"]
            if value.kind == "movie"
            else ["tv"]
            if value.kind == "series"
            else ["movie", "tv"]
        )
        candidates = []
        # Bound upstream fan-out to 20 detail requests, one discovery/search page per kind.
        for kind in kinds:
            endpoint = f"search/{kind}" if value.query.strip() else f"discover/{kind}"
            params = {"query": value.query.strip()} if value.query.strip() else {}
            payload = await self.request(endpoint, **params, include_adult="false", page=1)
            for row in payload.get("results", [])[:10]:
                candidates.append(await self.get(f"tmdb:{kind}:{row['id']}"))
        return candidates
