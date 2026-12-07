from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .errors import ErrorCode

Mood = Literal[
    "hafif", "gerilimli", "huzunlu", "umutlu", "akil_oyunu", "rahatlatici", "kisa", "aile"
]
Kind = Literal["series", "movie"]
Status = Literal["watching", "completed", "watchlist"]
Verdict = Literal["accepted", "rejected", "ignored"]
TitleId = Annotated[str, Field(min_length=1, max_length=100, description="Opaque catalogue ID")]
Limit = Annotated[int, Field(ge=1, le=25, strict=True, description="Maximum results, 1 to 25")]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchInput(Schema):
    query: str = Field(default="", max_length=200, description="Title text; empty for discovery")
    kind: Kind | None = Field(default=None, description="Film or series filter")
    genres: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(
        default_factory=list, max_length=8, description="All required genres, lowercase English"
    )
    mood: Mood | None = Field(default=None, description="Deterministic mood filter")
    year_min: int | None = Field(
        default=None, ge=1888, le=2100, description="Earliest release year"
    )
    year_max: int | None = Field(default=None, ge=1888, le=2100, description="Latest release year")
    max_runtime: int | None = Field(
        default=None, ge=1, le=1000, description="Maximum film or episode length in minutes"
    )
    limit: Limit = 10

    @model_validator(mode="after")
    def ordered_years(self):
        if (
            self.year_min is not None
            and self.year_max is not None
            and self.year_min > self.year_max
        ):
            raise ValueError("year_min must not exceed year_max")
        return self


class TitleInput(Schema):
    title_id: TitleId


class SimilarInput(TitleInput):
    limit: Annotated[int, Field(ge=1, le=10, strict=True, description="Maximum similar titles")] = 5


class CollectionInput(Schema):
    status: Status | None = Field(default=None, description="Optional library status filter")
    limit: Limit = 10


class FeedbackInput(TitleInput):
    verdict: Verdict = Field(description="Explicit user reaction; never infer from silence")
    mood: Mood | None = Field(default=None, description="Mood associated with the reaction")
    note: str | None = Field(default=None, max_length=400, description="Optional user note")


class TitleCard(Schema):
    id: str = Field(description="Stable catalogue ID, including source prefix")
    name: str = Field(description="Title name")
    kind: Kind = Field(description="Film or series")
    year: int = Field(description="First release year")
    runtime: int | None = Field(description="Film or episode runtime in minutes, null if unknown")
    genres: list[str] = Field(description="English genre names")
    summary: str = Field(max_length=400, description="Short spoiler-free catalogue synopsis")


class TitleDetail(TitleCard):
    tags: list[str] = Field(description="Deterministic mood and similarity tags")
    seasons: int | None = Field(default=None, description="Number of seasons if known")
    episodes: int | None = Field(default=None, description="Number of episodes if known")
    source: str = Field(description="seed, snapshot or tmdb; seed metadata is illustrative")


class CollectionItem(Schema):
    title: TitleCard = Field(description="Verified catalogue title")
    status: Status = Field(description="User library status")
    rating: float | None = Field(
        default=None, ge=0, le=10, description="Personal rating out of ten"
    )


class SimilarTitle(Schema):
    title: TitleCard = Field(description="Similar catalogue title")
    score: float = Field(description="Deterministic ranking score, not a probability")
    reasons: list[str] = Field(description="Genre, tag and year overlap explanations")


class FeedbackRecord(Schema):
    title_id: str = Field(description="Catalogue ID receiving feedback")
    verdict: Verdict = Field(description="Most recent explicit reaction to this title")
    mood: Mood | None = Field(description="Associated mood")


class ToolResult(Schema):
    ok: bool = Field(description="Whether the operation succeeded")
    error_code: ErrorCode | None = Field(default=None, description="Stable machine-readable error")
    message: str | None = Field(default=None, description="Safe human-readable error")
    retryable: bool = Field(default=False, description="Whether retrying may help")
    items: list[TitleCard | CollectionItem | SimilarTitle] | None = Field(
        default=None, description="Bounded search, collection or similarity results"
    )
    total: int | None = Field(default=None, description="Count after filters, when available")
    title: TitleDetail | None = Field(default=None, description="Verified title details")
    feedback: list[FeedbackRecord] | None = Field(
        default=None, description="Latest reactions, at most 25; use to avoid rejected suggestions"
    )
    feedback_id: str | None = Field(default=None, description="Stable feedback record ID")
    deduplicated: bool | None = Field(default=None, description="True on identical feedback retry")
