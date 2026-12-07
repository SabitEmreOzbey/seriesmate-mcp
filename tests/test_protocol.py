import asyncio
import os
import socket
import sys
from contextlib import asynccontextmanager

import httpx
import jsonschema
import uvicorn
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from seriesmate_mcp.server import create_server
from seriesmate_mcp.settings import Settings


async def assert_discovery(session):
    initialized = await session.initialize()
    assert "Seriesmate" in initialized.instructions
    tools = (await session.list_tools()).tools
    definitions = {t.name: t for t in tools}
    assert "search_titles" in definitions and "get_title" in definitions
    assert "user_id" not in definitions["get_user_collection"].inputSchema["properties"]
    result = await session.call_tool("search_titles", {"mood": "gerilimli", "max_runtime": 30})
    assert not result.isError and len(result.structuredContent["items"]) >= 3
    jsonschema.validate(result.structuredContent, definitions["search_titles"].outputSchema)
    titles = result.structuredContent["items"][:3]
    for title in titles:
        verified = await session.call_tool("get_title", {"title_id": title["id"]})
        assert verified.structuredContent["title"]["id"] == title["id"]
    malformed = await session.call_tool("search_titles", {"limit": 100})
    assert malformed.isError and malformed.structuredContent["error_code"] == "invalid_input"
    extra = await session.call_tool("get_user_collection", {"user_id": "u_demo_2"})
    assert extra.isError and extra.structuredContent["error_code"] == "invalid_input"
    return titles


async def test_stdio_real_process(tmp_path):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "seriesmate_mcp.server"],
        env={
            **os.environ,
            "SERIESMATE_DATA_DIR": str(tmp_path),
            "SERIESMATE_TRANSPORT": "stdio",
            "SERIESMATE_MODE": "seed",
        },
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        titles = await assert_discovery(session)
        reaction = {"title_id": titles[0]["id"], "verdict": "rejected"}
        first = await session.call_tool("log_feedback", reaction)
        retry = await session.call_tool("log_feedback", reaction)
        assert first.structuredContent["feedback_id"] == retry.structuredContent["feedback_id"]
        assert retry.structuredContent["deduplicated"]


@asynccontextmanager
async def running_http(settings):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen()
    port = sock.getsockname()[1]
    config = uvicorn.Config(create_server(settings).streamable_http_app(), log_level="error")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        for _ in range(100):
            if server.started:
                break
            if task.done():
                await task
            await asyncio.sleep(0.01)
        assert server.started
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        server.should_exit = True
        await asyncio.wait_for(task, timeout=5)
        sock.close()


async def test_http_bearer_real_protocol(tmp_path):
    settings = Settings(
        transport="streamable-http",
        data_dir=tmp_path,
        api_keys={
            "test-write": {"user_id": "u_demo_1", "scopes": ["read", "write"]},
            "test-read": {"user_id": "u_demo_2", "scopes": ["read"]},
        },
    )
    async with running_http(settings) as url:
        async with httpx.AsyncClient() as client:
            unauthorized = await client.post(url, json={})
            assert unauthorized.status_code == 401
            wrong = await client.post(url, headers={"Authorization": "Bearer wrong"}, json={})
            assert wrong.status_code == 401
        async with (
            httpx.AsyncClient(headers={"Authorization": "Bearer test-write"}) as client,
            streamable_http_client(url, http_client=client) as (read, write, _),
            ClientSession(read, write) as session,
        ):
            await assert_discovery(session)
        async with (
            httpx.AsyncClient(headers={"Authorization": "Bearer test-read"}) as client,
            streamable_http_client(url, http_client=client) as (read, write, _),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            library = await session.call_tool("get_user_collection", {})
            assert {i["title"]["id"] for i in library.structuredContent["items"]} == {
                "seed:006",
                "seed:032",
                "seed:010",
            }
            forbidden = await session.call_tool(
                "log_feedback", {"title_id": "seed:003", "verdict": "accepted"}
            )
            assert forbidden.isError and forbidden.structuredContent["error_code"] == "forbidden"


async def test_public_demo_has_only_catalogue_tools(tmp_path):
    settings = Settings(transport="streamable-http", http_auth="demo", data_dir=tmp_path)
    async with (
        running_http(settings) as url,
        streamable_http_client(url) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        assert {t.name for t in (await session.list_tools()).tools} == {
            "search_titles",
            "get_title",
            "get_similar_titles",
        }
        result = await session.call_tool("search_titles", {"mood": "gerilimli", "max_runtime": 30})
        assert result.structuredContent["ok"]
        hidden = await session.call_tool("get_user_collection", {})
        assert hidden.isError and hidden.structuredContent["error_code"] == "forbidden"


async def test_http_rate_limit(tmp_path):
    settings = Settings(
        transport="streamable-http", http_auth="demo", data_dir=tmp_path, rate_limit=1
    )
    async with (
        running_http(settings) as url,
        streamable_http_client(url) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        first = await session.call_tool("get_title", {"title_id": "seed:003"})
        second = await session.call_tool("get_title", {"title_id": "seed:003"})
        assert first.structuredContent["ok"]
        assert second.structuredContent["error_code"] == "rate_limited"


async def test_oauth_discovery_and_challenge(tmp_path):
    settings = Settings(
        transport="streamable-http",
        http_auth="oauth",
        data_dir=tmp_path,
        oauth_issuer="https://identity.example.com/",
        oauth_jwks_url="https://identity.example.com/jwks",
        oauth_audience="https://mcp.example.com/mcp",
        public_url="https://mcp.example.com/mcp",
    )
    async with running_http(settings) as url, httpx.AsyncClient() as client:
        response = await client.post(url, json={})
        assert response.status_code == 401
        assert "resource_metadata" in response.headers["www-authenticate"]
        metadata = await client.get(
            url.replace("/mcp", "/.well-known/oauth-protected-resource/mcp")
        )
        assert metadata.status_code == 200
        assert metadata.json()["resource"] == settings.public_url
        assert metadata.json()["authorization_servers"] == [settings.oauth_issuer]


async def test_required_null_output_fields_are_preserved(tmp_path, monkeypatch):
    server = create_server(Settings(data_dir=tmp_path))
    title = server.service.catalog.get("seed:003").model_copy(update={"runtime": None})
    monkeypatch.setattr(server.service.catalog, "get", lambda _: title)
    result = await server.call_tool("get_title", {"title_id": "seed:003"})
    assert result.structuredContent["title"]["runtime"] is None
    jsonschema.validate(result.structuredContent, (await server.list_tools())[1].outputSchema)


async def test_oauth_authenticated_session_and_scope_enforcement(tmp_path, monkeypatch):
    import time
    from types import SimpleNamespace

    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(
        jwt.PyJWKClient,
        "get_signing_key_from_jwt",
        lambda self, token: SimpleNamespace(key=key.public_key()),
    )
    settings = Settings(
        transport="streamable-http",
        http_auth="oauth",
        data_dir=tmp_path,
        oauth_issuer="https://issuer.example/",
        oauth_jwks_url="https://issuer.example/jwks",
        oauth_audience="https://mcp.example/mcp",
        public_url="https://mcp.example/mcp",
        subject_users={"subject-two": "u_demo_2"},
    )
    claims = {
        "iss": settings.oauth_issuer,
        "aud": settings.oauth_audience,
        "sub": "subject-two",
        "iat": int(time.time()),
        "exp": int(time.time()) + 300,
        "scope": "read",
    }
    token = jwt.encode(claims, key, algorithm="RS256")
    async with (
        running_http(settings) as url,
        httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}) as client,
        streamable_http_client(url, http_client=client) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        library = await session.call_tool("get_user_collection", {})
        assert library.structuredContent["ok"]
        assert {i["title"]["id"] for i in library.structuredContent["items"]} == {
            "seed:006",
            "seed:032",
            "seed:010",
        }
        denied = await session.call_tool(
            "log_feedback", {"title_id": "seed:003", "verdict": "accepted"}
        )
        assert denied.isError and denied.structuredContent["error_code"] == "forbidden"
