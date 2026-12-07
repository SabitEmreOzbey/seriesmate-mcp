import httpx
import pytest

from seriesmate_mcp.errors import DomainError
from seriesmate_mcp.schemas import SearchInput
from seriesmate_mcp.tmdb import TMDB


async def test_search_and_detail_with_mock_upstream():
    def handler(request):
        if "/search/" in request.url.path:
            return httpx.Response(200, json={"results": [{"id": 42}]})
        return httpx.Response(
            200,
            json={
                "id": 42,
                "title": "Demo Film",
                "release_date": "2020-01-01",
                "runtime": 90,
                "genres": [{"id": 53}],
                "overview": "x" * 500,
            },
        )

    provider = TMDB("private-key", 2000, httpx.MockTransport(handler))
    result = await provider.candidates(SearchInput(query="Demo", kind="movie"))
    assert len(result) == 1 and result[0].id == "tmdb:movie:42"
    assert result[0].runtime == 90 and len(result[0].summary) == 400


@pytest.mark.parametrize(
    "status,code", [(404, "not_found"), (429, "rate_limited"), (500, "upstream_error")]
)
async def test_upstream_error_does_not_leak_key(status, code):
    provider = TMDB("private-key", 2000, httpx.MockTransport(lambda r: httpx.Response(status)))
    with pytest.raises(DomainError) as error:
        await provider.get("tmdb:movie:42")
    assert error.value.code == code and "private-key" not in str(error.value)


async def test_timeout():
    def handler(request):
        raise httpx.ReadTimeout("private-key", request=request)

    provider = TMDB("private-key", 2000, httpx.MockTransport(handler))
    with pytest.raises(DomainError) as error:
        await provider.get("tmdb:tv:42")
    assert error.value.code == "timeout" and error.value.retryable


@pytest.mark.parametrize(
    "title_id", ["https://evil.example", "tmdb:person:1", "tmdb:movie:1/credits"]
)
def test_id_cannot_change_upstream_path(title_id):
    with pytest.raises(DomainError):
        TMDB.parse_id(title_id)
