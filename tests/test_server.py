import asyncio
import json
import logging
from importlib.metadata import version as pkg_version
from pathlib import Path
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree

import pytest
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from starlette.testclient import TestClient

from verychic_mcp import server as server_module
from verychic_mcp.errors import NotFound
from verychic_mcp.landing import PUBLIC_URL
from verychic_mcp.server import LOGO_URL, _log_usage, build_server, resolve_transport
from verychic_mcp.themes import THEME_NAMES

FIX = Path(__file__).parent / "fixtures"


def _load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def _call(coro):
    """Run a tool call and keep the (content, structured) pair used throughout.

    mcp 2.x returns a CallToolResult object where v1 returned that pair directly.
    """
    result = asyncio.run(coro)
    return result.content, result.structured_content


class RouterClient:
    def __init__(self, raise_on_details=None):
        self._raise_on_details = raise_on_details
        self.calls = []

    def get_json(self, url, params=None):
        self.calls.append((url, params))
        if self._raise_on_details is not None and "/hotel/" in url:
            raise self._raise_on_details
        if "/products.json" in url:
            return _load("products_sample.json")
        if "/hotel/" in url:
            return _load("hotel_sample.json")
        if "/preview.json" in url:
            return _load("preview_sample.json")
        if "checkin-availabilities" in url:
            return _load("checkin_availabilities_sample.json")
        raise AssertionError(url)


def test_resolve_transport_defaults_to_stdio():
    assert resolve_transport([]) == ("stdio", "127.0.0.1", 8000)


def test_resolve_transport_http_with_host_port():
    assert resolve_transport(
        ["--transport", "streamable-http", "--host", "0.0.0.0", "--port", "9000"]
    ) == ("streamable-http", "0.0.0.0", 9000)


def test_build_server_registers_two_tools():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    names = {t.name for t in asyncio.run(srv.list_tools())}
    assert names == {"verychic_search_offers", "verychic_offer_details"}


def test_tools_declare_readonly_annotations():
    # Glama TDQS rewards explicit behavioural annotations. Both tools are
    # read-only and hit a live external API: readOnlyHint + openWorldHint, plus a
    # human-friendly title, must be advertised.
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    tools = {t.name: t for t in asyncio.run(srv.list_tools())}
    for name, t in tools.items():
        ann = t.annotations
        assert ann is not None, name
        assert ann.read_only_hint is True, name
        assert ann.open_world_hint is True, name
        assert ann.title, name


def test_tools_declare_output_schema():
    # Glama explicitly penalises the missing output schema. Each tool must expose one.
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    tools = {t.name: t for t in asyncio.run(srv.list_tools())}
    for name, t in tools.items():
        assert t.output_schema is not None, name


def test_search_offers_structured_result_matches_schema():
    # The typed return must produce structured content whose shape matches what the
    # tool actually returns (offer fields + the computed offer_url).
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    _content, structured = _call(srv.call_tool("verychic_search_offers", {"limit": 5}))
    assert structured is not None
    assert "result" in structured and structured["result"], "expected at least one offer"
    first = structured["result"][0]
    assert "source" in first and "external_id" in first
    assert "offer_url" in first


def test_offer_details_structured_result_matches_schema():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    _content, structured = _call(srv.call_tool(
        "verychic_offer_details", {"source": "ORCHESTRA", "external_id": 44983}))
    assert structured is not None
    assert "offer" in structured and "offer_url" in structured["offer"]
    assert "availabilities" in structured
    assert "availabilities_supported" in structured
    assert "cheapest_price" in structured


def test_build_server_declares_icon_and_website():
    # The custom remote connector shows a generic globe unless the server declares
    # an icon in serverInfo. We expose the project logo (raw GitHub URL) + website.
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    assert srv.website_url == "https://github.com/jordantete/verychic-mcp"
    assert srv.icons, "server should declare at least one icon"
    icon = srv.icons[0]
    assert icon.src.endswith("assets/logo.png")
    assert icon.mime_type == "image/png"


def test_build_server_declares_its_own_version():
    # v1 filled serverInfo.version with the SDK's version; 2.x leaves the field to us,
    # and an empty string tells a client nothing. Report the installed package version.
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    assert srv.version == pkg_version("verychic-mcp")
    assert srv.version


def test_tool_errors_reach_the_client_with_their_message():
    """Our errors carry actionable guidance; it must survive the MCP boundary.

    mcp 2.x forwards the text of a ToolError to the model but masks every other
    exception as a bare "Error executing tool <name>", so a raw VeryChicError would
    lose its message. UnexpectedToolError is the masked kind — assert we never get it.
    """
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with pytest.raises(ToolError) as exc_info:
        asyncio.run(srv.call_tool("verychic_search_offers", {"near_lat": 45.0}))
    assert not isinstance(exc_info.value, UnexpectedToolError)
    assert "near_lat and near_lng" in str(exc_info.value)


def test_upstream_tool_errors_reach_the_client_too():
    # Same guarantee for an error raised deeper, from the API layer (NotFound).
    srv = build_server(
        client=RouterClient(raise_on_details=NotFound("offer or route not found")),
        channel_version="26.06.18.00",
    )
    with pytest.raises(ToolError) as exc_info:
        asyncio.run(srv.call_tool(
            "verychic_offer_details", {"source": "ORCHESTRA", "external_id": 1}))
    assert not isinstance(exc_info.value, UnexpectedToolError)
    assert "not found" in str(exc_info.value)


def test_favicon_route_redirects_to_logo():
    # Remote connectors take their icon from the domain favicon, not serverInfo,
    # so we redirect /favicon.ico to the public logo.
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app()) as c:
        r = c.get("/favicon.ico", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"] == LOGO_URL


def test_root_page_links_icon():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app()) as c:
        r = c.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert LOGO_URL in r.text
    # Landing content: the tools and the live endpoint (built from the Host header).
    assert "verychic_search_offers" in r.text
    assert "verychic_offer_details" in r.text
    assert "https://testserver/mcp" in r.text


def test_public_crawl_metadata_uses_canonical_origin_without_upstream_calls():
    upstream = RouterClient()
    srv = build_server(client=upstream, channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app()) as c:
        page = c.get("/", headers={"host": "mirror.example"})
        robots = c.get("/robots.txt", headers={"host": "mirror.example"})
        sitemap = c.get("/sitemap.xml", headers={"host": "mirror.example"})

    assert page.status_code == robots.status_code == sitemap.status_code == 200
    assert f'<link rel="canonical" href="{PUBLIC_URL}">' in page.text
    assert f'<meta property="og:url" content="{PUBLIC_URL}">' in page.text
    # Connection snippets still target the visited server, even on a mirror.
    assert "https://mirror.example/mcp" in page.text
    assert "text/plain" in robots.headers["content-type"]
    assert f"Sitemap: {PUBLIC_URL}sitemap.xml" in robots.text
    assert "application/xml" in sitemap.headers["content-type"]
    root = ElementTree.fromstring(sitemap.content)
    assert root.tag == "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset"
    locations = root.findall("{*}url/{*}loc")
    assert [loc.text for loc in locations] == [PUBLIC_URL]
    assert upstream.calls == []

    policy = RobotFileParser()
    policy.parse(robots.text.splitlines())
    for bot in ("Googlebot", "bingbot", "OAI-SearchBot", "Claude-SearchBot", "PerplexityBot"):
        for path in ("/", "/sitemap.xml", "/assets/connect-claude-desktop-poster.png"):
            assert policy.can_fetch(bot, PUBLIC_URL.rstrip("/") + path), (bot, path)
        assert not policy.can_fetch(bot, PUBLIC_URL + "mcp")
        assert not policy.can_fetch(bot, PUBLIC_URL + "mcp?session=example")


@pytest.mark.parametrize("path", ["/", "/robots.txt", "/sitemap.xml"])
def test_public_pages_support_head(path):
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app()) as c:
        response = c.head(path)
    assert response.status_code == 200
    assert response.content == b""


def test_safe_host_rejects_injection():
    from verychic_mcp.server import _safe_host
    # A malicious Host header must never be reflected into the page.
    assert _safe_host('evil"><script>alert(1)</script>') == "verychic-mcp.fly.dev"
    assert _safe_host(None) == "verychic-mcp.fly.dev"
    assert _safe_host("") == "verychic-mcp.fly.dev"
    # Legitimate hosts (with port) pass through unchanged.
    assert _safe_host("verychic-mcp.fly.dev") == "verychic-mcp.fly.dev"
    assert _safe_host("localhost:8000") == "localhost:8000"


def test_root_page_does_not_reflect_malicious_host():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app()) as c:
        r = c.get("/", headers={"host": "a.example/../<svg onload=alert(1)>"})
    assert r.status_code == 200
    assert "<svg onload" not in r.text
    assert "https://verychic-mcp.fly.dev/mcp" in r.text


def test_render_landing_injects_endpoint():
    from verychic_mcp.landing import PYPI_URL, render_landing
    html = render_landing("https://example.test/mcp")
    assert "https://example.test/mcp" in html
    assert "__ENDPOINT__" not in html  # all tokens replaced
    assert "__LOGO_URL__" not in html
    assert "__VIDEO_URL__" not in html
    assert "__POSTER_URL__" not in html
    assert PYPI_URL in html


def test_landing_video_and_poster_are_app_served():
    # The demo video must be served by the app (correct Content-Type), not from
    # GitHub raw (which serves .mp4 as application/octet-stream + nosniff).
    from verychic_mcp.landing import POSTER_URL, VIDEO_URL, render_landing
    assert VIDEO_URL == "/assets/connect-claude-desktop.mp4"
    assert POSTER_URL == "/assets/connect-claude-desktop-poster.png"
    html = render_landing("https://example.test/mcp")
    assert 'src="/assets/connect-claude-desktop.mp4"' in html
    assert 'poster="/assets/connect-claude-desktop-poster.png"' in html


def test_assets_route_serves_video_with_video_mime():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app()) as c:
        r = c.get("/assets/connect-claude-desktop.mp4")
    assert r.status_code == 200
    assert r.headers["content-type"] == "video/mp4"
    assert int(r.headers["content-length"]) > 0


def test_assets_route_serves_poster_as_png():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app()) as c:
        r = c.get("/assets/connect-claude-desktop-poster.png")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"


def test_assets_route_404_for_unknown_name():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app()) as c:
        r = c.get("/assets/does-not-exist.mp4")
    assert r.status_code == 404


def test_assets_route_404_for_path_traversal():
    # Only whitelisted basenames are served; traversal must never reach the repo.
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app()) as c:
        r = c.get("/assets/..%2f..%2fpyproject.toml")
    assert r.status_code == 404


def test_server_accepts_a_public_host_header():
    # Remote deployment behind a proxy (Fly) presents a public Host. v1 needed an
    # explicit DNS-rebinding opt-out for that; mcp 2.x only guards a localhost bind,
    # so we assert the behaviour that matters rather than the vanished setting.
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with TestClient(srv.streamable_http_app(host="0.0.0.0")) as c:
        r = c.post(
            "/mcp",
            headers={
                "Host": "verychic-mcp.fly.dev",
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            },
            json={
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18", "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1"},
                },
            },
        )
    assert r.status_code == 200, r.text
    assert "Invalid Host header" not in r.text


def test_search_offers_structured_result_has_new_fields():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    _content, structured = _call(srv.call_tool("verychic_search_offers", {"limit": 5}))
    assert structured is not None and structured["result"]
    first = structured["result"][0]
    for key in ("stars", "price_label", "price_with_flights", "flights_included", "rating"):
        assert key in first, key


def test_search_offers_accepts_sort_and_filter_params():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    _content, structured = _call(srv.call_tool(
        "verychic_search_offers", {"sort_by": "discount", "min_discount": 50}))
    assert structured is not None
    assert structured["result"], "expected at least one offer with discount >= 50 in the fixture"
    discounts = [o["discount"] for o in structured["result"]]
    assert discounts == sorted(discounts, reverse=True)
    assert all(d >= 50 for d in discounts)


def test_search_offers_geo_params_return_distance_km():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    _content, structured = _call(srv.call_tool(
        "verychic_search_offers",
        {"near_lat": 48.8566, "near_lng": 2.3522, "sort_by": "distance", "limit": 5}))
    assert structured is not None and structured["result"]
    first = structured["result"][0]
    assert "distance_km" in first
    # nearest-first: the French offer (id 25122, ~112 km) leads
    assert first["external_id"] == 25122
    assert first["distance_km"] is not None


def test_search_offers_distance_km_null_without_center():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    _content, structured = _call(srv.call_tool("verychic_search_offers", {"limit": 1}))
    assert structured is not None and structured["result"]
    assert structured["result"][0]["distance_km"] is None


def test_search_offers_tool_theme_enum_matches_mapping():
    # Sync-guard: the tool's `theme` enum must stay in sync with THEME_TO_CODES (anti-drift).
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    tools = {t.name: t for t in asyncio.run(srv.list_tools())}
    schema = tools["verychic_search_offers"].input_schema
    prop = schema["properties"]["theme"]
    # Optional[Literal[...]] renders as anyOf: [{enum: [...]}, {type: null}].
    # Find the branch that carries the enum values without hardcoding the index.
    enum = next(b["enum"] for b in prop["anyOf"] if "enum" in b)
    assert set(enum) == set(THEME_NAMES)


def test_search_offers_filters_by_theme():
    # End-to-end through the tool: the theme filter narrows results and every
    # returned offer carries the requested theme in its decoded `themes`.
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    _content, structured = _call(srv.call_tool(
        "verychic_search_offers", {"theme": "luxury"}))
    assert structured is not None
    assert structured["result"], "expected at least one 'luxury' offer in the fixture"
    assert all("luxury" in o["themes"] for o in structured["result"])


class _Ctx:
    def __init__(self, method, params):
        self.method = method
        self.params = params


def _run_middleware(method, params):
    calls = []

    async def call_next(ctx):
        calls.append(ctx)
        return "handler-result"

    result = asyncio.run(_log_usage(_Ctx(method, params), call_next))
    return result, calls


def test_log_usage_records_client_on_initialize(caplog):
    with caplog.at_level(logging.INFO, logger="verychic_mcp.server"):
        _run_middleware("initialize", {"clientInfo": {"name": "claude-ai", "version": "1.4"}})
    assert "client=claude-ai" in caplog.text
    assert "version=1.4" in caplog.text


def test_log_usage_records_tool_name(caplog):
    with caplog.at_level(logging.INFO, logger="verychic_mcp.server"):
        _run_middleware("tools/call", {"name": "verychic_search_offers"})
    assert "tool=verychic_search_offers" in caplog.text


def test_log_usage_tolerates_missing_fields(caplog):
    with caplog.at_level(logging.INFO, logger="verychic_mcp.server"):
        _run_middleware("initialize", None)
    assert "client=?" in caplog.text


def test_log_usage_passes_through_to_handler(caplog):
    with caplog.at_level(logging.INFO, logger="verychic_mcp.server"):
        result, calls = _run_middleware("resources/list", {})
    assert result == "handler-result"
    assert len(calls) == 1
    assert "mcp client" not in caplog.text
    assert "mcp tool" not in caplog.text


def test_log_usage_middleware_is_wired_for_http():
    srv = build_server(client=RouterClient(), channel_version="x", log_usage=True)
    assert _log_usage in srv.middleware


def test_log_usage_middleware_is_absent_on_stdio():
    srv = build_server(client=RouterClient(), channel_version="x", log_usage=False)
    assert _log_usage not in srv.middleware


def test_main_runs_http_transport_stateless(monkeypatch):
    runs = []

    class FakeServer:
        def run(self, **kwargs):
            runs.append(kwargs)

    monkeypatch.setattr(server_module, "build_server", lambda **_: FakeServer())
    server_module.main(["--transport", "streamable-http", "--port", "9000"])
    assert runs == [{"transport": "streamable-http", "host": "127.0.0.1", "port": 9000,
                     "stateless_http": True}]


def test_stateless_http_serves_tool_calls_and_logs_usage(caplog):
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00", log_usage=True)
    headers = {"Accept": "application/json, text/event-stream"}
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "claude-ai", "version": "1.4"}}}
    call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "verychic_search_offers", "arguments": {}}}
    app = srv.streamable_http_app(stateless_http=True, host="0.0.0.0")
    with caplog.at_level(logging.INFO, logger="verychic_mcp.server"), TestClient(app) as c:
        r_init = c.post("/mcp", json=init, headers=headers)
        r_call = c.post("/mcp", json=call, headers=headers)
    assert r_init.status_code == 200
    assert "mcp-session-id" not in r_init.headers
    assert r_call.status_code == 200
    assert '"isError":false' in r_call.text.replace(" ", "")
    assert "client=claude-ai" in caplog.text
    assert "tool=verychic_search_offers" in caplog.text


def test_log_usage_strips_forged_lines_from_client_name(caplog):
    evil = "x\nmcp client=claude-ai version=9.9.9\nmcp tool=verychic_search_offers"
    with caplog.at_level(logging.INFO, logger="verychic_mcp.server"):
        _run_middleware("initialize", {"clientInfo": {"name": evil, "version": "1"}})
    assert len(caplog.records) == 1
    assert "\n" not in caplog.records[0].getMessage()
    assert "client=claude-ai" not in caplog.text


def test_log_usage_strips_forged_lines_from_tool_name(caplog):
    with caplog.at_level(logging.INFO, logger="verychic_mcp.server"):
        _run_middleware("tools/call", {"name": "a\nmcp client=spoofed version=1"})
    assert len(caplog.records) == 1
    assert "client=spoofed" not in caplog.text


def test_log_usage_bounds_field_length(caplog):
    with caplog.at_level(logging.INFO, logger="verychic_mcp.server"):
        _run_middleware("initialize", {"clientInfo": {"name": "z" * 5000, "version": "1"}})
    assert len(caplog.records[0].getMessage()) < 200


def test_offer_details_exposes_months_argument():
    # api.offer_details has always accepted `months`, but the tool did not expose it,
    # locking every caller to the default ~5-month window.
    client = RouterClient()
    srv = build_server(client=client, channel_version="26.06.18.00")
    _call(srv.call_tool("verychic_offer_details", {
        "source": "ORCHESTRA", "external_id": 44983, "months": ["01/2027", "02/2027"]}))
    params = next(p for u, p in client.calls if "checkin-availabilities" in u)
    assert params["monthYear"] == "01/2027,02/2027"


def test_offer_details_malformed_month_reaches_client_with_guidance():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    with pytest.raises(ToolError) as exc_info:
        asyncio.run(srv.call_tool("verychic_offer_details", {
            "source": "ORCHESTRA", "external_id": 44983, "months": ["janvier 2027"]}))
    assert not isinstance(exc_info.value, UnexpectedToolError)
    assert "MM/YYYY" in str(exc_info.value)


def test_offer_details_structured_result_exposes_opinion_fields():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    _content, structured = _call(srv.call_tool(
        "verychic_offer_details", {"source": "ORCHESTRA", "external_id": 44983}))
    offer = structured["offer"]
    assert offer["opinion_count"] == 67
    assert offer["rating_room"] == 9.2


def test_offer_details_structured_result_exposes_availabilities_by_month():
    srv = build_server(client=RouterClient(), channel_version="26.06.18.00")
    _content, structured = _call(srv.call_tool(
        "verychic_offer_details", {"source": "ORCHESTRA", "external_id": 44983}))
    assert structured["availabilities_by_month"] == [
        {"month": "06/2026", "min_price": 169, "currency": "EUR", "dates_available": 5}]
