import pytest

from seriesmate_mcp.auth import AuthContext
from seriesmate_mcp.schemas import ToolResult


async def test_discovery_filters_and_verification(service, user):
    result = await service.invoke("search_titles", {"mood": "gerilimli", "max_runtime": 30}, user)
    assert result.ok and result.total >= 3
    assert len(result.items) <= 10
    for item in result.items:
        assert item.runtime <= 30
        verified = await service.invoke("get_title", {"title_id": item.id}, user)
        assert verified.ok and verified.title.id == item.id
        assert len(verified.title.summary) <= 400
        assert "tense" in verified.title.tags or set(verified.title.genres) & {
            "thriller",
            "crime",
            "mystery",
        }


async def test_library_user_isolation(service, user):
    other = AuthContext("u_demo_2", frozenset({"read", "write"}))
    one = await service.invoke("get_user_collection", {}, user)
    two = await service.invoke("get_user_collection", {}, other)
    assert one.ok and two.ok
    assert {i.title.id for i in one.items} == {"seed:001", "seed:021", "seed:031"}
    assert {i.title.id for i in two.items} == {"seed:006", "seed:032", "seed:010"}
    forged = await service.invoke("get_user_collection", {"user_id": "u_demo_2"}, user)
    assert not forged.ok and forged.error_code == "invalid_input"


async def test_seen_and_rejected_removed_before_limit(service, user):
    result = await service.invoke("search_titles", {"limit": 25}, user)
    assert not {"seed:001", "seed:021"} & {i.id for i in result.items}
    feedback = {"title_id": "seed:003", "verdict": "rejected", "mood": "gerilimli"}
    first = await service.invoke("log_feedback", feedback, user)
    retry = await service.invoke("log_feedback", feedback, user)
    assert first.ok and not first.deduplicated
    assert retry.ok and retry.deduplicated and retry.feedback_id == first.feedback_id
    result = await service.invoke("search_titles", {"limit": 25}, user)
    assert "seed:003" not in {i.id for i in result.items}
    library = await service.invoke("get_user_collection", {}, user)
    assert library.feedback[0].verdict == "rejected"
    other = AuthContext("u_demo_2", frozenset({"read", "write"}))
    other_result = await service.invoke("search_titles", {"query": "Coherence"}, other)
    assert other_result.items[0].id == "seed:003"
    accepted = await service.invoke("log_feedback", {**feedback, "verdict": "accepted"}, user)
    assert accepted.feedback_id != first.feedback_id
    result = await service.invoke("search_titles", {"query": "Coherence"}, user)
    assert result.items[0].id == "seed:003"


async def test_similar_ranking_has_explanations(service, user):
    result = await service.invoke("get_similar_titles", {"title_id": "seed:003"}, user)
    assert result.ok and len(result.items) == 5
    assert result.items[0].score >= result.items[-1].score
    assert all(i.reasons and i.title.id != "seed:003" for i in result.items)


@pytest.mark.parametrize(
    "name,args,code",
    [
        ("search_titles", {"limit": 0}, "invalid_input"),
        ("search_titles", {"limit": 26}, "invalid_input"),
        ("search_titles", {"limit": True}, "invalid_input"),
        ("search_titles", {"year_min": 2020, "year_max": 2000}, "invalid_input"),
        ("search_titles", {"mood": "made-up"}, "invalid_input"),
        ("search_titles", {"query": "x" * 201}, "invalid_input"),
        ("get_title", {"title_id": "absent"}, "not_found"),
        ("get_title", {"title_id": "' OR 1=1 --"}, "not_found"),
        ("log_feedback", {"title_id": "seed:003", "verdict": "great"}, "invalid_input"),
        ("log_feedback", {"title_id": "absent", "verdict": "accepted"}, "not_found"),
        ("get_similar_titles", {"title_id": "seed:003", "limit": 11}, "invalid_input"),
        ("unknown", {}, "not_found"),
    ],
)
async def test_errors(service, user, name, args, code):
    result = await service.invoke(name, args, user)
    assert not result.ok and result.error_code == code
    ToolResult.model_validate(result.model_dump())


async def test_empty_results_and_collection_filter(service, user):
    empty = await service.invoke("search_titles", {"query": "no-such-title"}, user)
    assert empty.ok and empty.items == [] and empty.total == 0
    library = await service.invoke("get_user_collection", {"status": "completed"}, user)
    assert library.ok and len(library.items) == 1 and library.items[0].status == "completed"


@pytest.mark.parametrize(
    "mood", ["hafif", "gerilimli", "huzunlu", "umutlu", "akil_oyunu", "rahatlatici", "kisa", "aile"]
)
async def test_all_moods_have_seed_matches(service, user, mood):
    result = await service.invoke("search_titles", {"mood": mood}, user)
    assert result.ok and result.total > 0
