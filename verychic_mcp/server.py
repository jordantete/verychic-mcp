"""MCP server (MCPServer) exposing the 2 VeryChic tools, dual transport."""
from __future__ import annotations

import argparse
import logging
import re
from dataclasses import asdict
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as pkg_version
from typing import Annotated, Literal

from mcp.server.context import CallNext, HandlerResult, ServerRequestContext
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import Icon, ToolAnnotations
from pydantic import Field
from starlette.responses import (
    FileResponse,
    HTMLResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)

from . import api
from .assets import ASSET_MEDIA_TYPES, resolve_asset
from .discovery import get_channel_version
from .errors import VeryChicError
from .http_client import VeryChicClient
from .landing import LOGO_URL, PUBLIC_URL, WEBSITE_URL, render_landing
from .models import OfferDetailsOut, OfferOut
from .themes import THEME_NAMES

# Both tools are read-only, side-effect free, and reach a live external API
# (the public VeryChic catalogue). Advertising these hints lets clients reason
# about the tools without parsing prose, and lifts the Glama TDQS score.
_READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
)

# Hostname chars + optional port only. Rejecting anything else keeps the (attacker-
# controlled) Host header out of the landing HTML — no reflected XSS possible.
_HOST_RE = re.compile(r"^[A-Za-z0-9.\-:]+$")
_DEFAULT_HOST = "verychic-mcp.fly.dev"

_logger = logging.getLogger(__name__)

# clientInfo and the tool name are caller-supplied on a public endpoint: a newline
# in either forges whole log lines, so keep only printable, bounded text.
_LOG_SAFE_RE = re.compile(r"[^A-Za-z0-9._\-/ ]")


def _log_safe(raw: object) -> str:
    if raw is None:
        return "?"
    return _LOG_SAFE_RE.sub("", str(raw))[:64] or "?"


def _server_version() -> str:
    """Our own version for serverInfo. v1 reported the SDK's; 2.x leaves it to us."""
    try:
        return pkg_version("verychic-mcp")
    except PackageNotFoundError:  # running from a source tree without an install
        return "0+unknown"


def _safe_host(raw: str | None) -> str:
    return raw if raw and _HOST_RE.match(raw) else _DEFAULT_HOST


def resolve_transport(argv: list[str]) -> tuple[str, str, int]:
    parser = argparse.ArgumentParser(prog="verychic-mcp")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    ns = parser.parse_args(argv)
    return ns.transport, ns.host, ns.port


async def _log_usage(ctx: ServerRequestContext, call_next: CallNext) -> HandlerResult:
    """Log the connecting client and each tool invoked.

    Every MCP message is a "POST /mcp" in the access log, so the handshake's
    clientInfo and the tool name are the only things that tell callers apart.
    """
    params = ctx.params or {}
    if ctx.method == "initialize":
        info = params.get("clientInfo") or {}
        _logger.info(
            "mcp client=%s version=%s", _log_safe(info.get("name")), _log_safe(info.get("version"))
        )
    elif ctx.method == "tools/call":
        _logger.info("mcp tool=%s", _log_safe(params.get("name")))
    return await call_next(ctx)


def _as_tool_error(exc: VeryChicError) -> ToolError:
    """Carry one of our messages across the MCP boundary.

    mcp 2.x forwards the text of a ToolError to the model, but treats any other
    exception as a crash and masks it as "Error executing tool <name>". Every
    error in errors.py is anticipated and actionable, so it must cross as a
    ToolError or its guidance never reaches the caller.
    """
    return ToolError(str(exc))


def _offer_dict(offer) -> dict:
    d = asdict(offer)
    d["offer_url"] = offer.offer_url
    return d


def build_server(*, client=None, channel_version=None, log_usage: bool = True) -> MCPServer:
    client = client if client is not None else VeryChicClient()
    if channel_version is None:
        channel_version = get_channel_version(client)
    # Since mcp 2.x, DNS-rebinding protection auto-enables only for a localhost bind,
    # so the public Host presented by our proxy (Fly) is accepted with no configuration —
    # the explicit opt-out v1 needed here is gone, and the SDK default stands.
    # Declare a website and an icon in serverInfo so clients (e.g. a Claude Desktop
    # custom connector) can show the project logo instead of the generic placeholder.
    mcp = MCPServer(
        "verychic",
        version=_server_version(),
        website_url=WEBSITE_URL,
        icons=[Icon(src=LOGO_URL, mime_type="image/png", sizes=["512x512"])],
        middleware=[_log_usage] if log_usage else [],
    )

    # The HTTP origin also serves a favicon (redirect to the public logo) and a
    # landing page at "/", so visiting the deployment URL shows a real page.
    @mcp.custom_route("/favicon.ico", methods=["GET"])
    async def favicon(request):  # noqa: ANN001, ANN202
        return RedirectResponse(LOGO_URL)

    @mcp.custom_route("/", methods=["GET", "HEAD"])
    async def index(request):  # noqa: ANN001, ANN202
        host = _safe_host(request.headers.get("host"))
        return HTMLResponse(render_landing(f"https://{host}/mcp"))

    @mcp.custom_route("/robots.txt", methods=["GET", "HEAD"])
    async def robots(request):  # noqa: ANN001, ANN202
        return PlainTextResponse(
            "User-agent: *\nDisallow: /mcp\nAllow: /\n\n"
            f"Sitemap: {PUBLIC_URL}sitemap.xml\n"
        )

    @mcp.custom_route("/sitemap.xml", methods=["GET", "HEAD"])
    async def sitemap(request):  # noqa: ANN001, ANN202
        # Only canonical, indexable pages belong here, not the MCP transport.
        return Response(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"  <url><loc>{PUBLIC_URL}</loc></url>\n"
            "</urlset>\n",
            media_type="application/xml",
        )

    # The landing's demo video + poster are served here with the correct
    # Content-Type (GitHub raw serves .mp4 as application/octet-stream + nosniff,
    # which Safari/iOS can refuse). Only whitelisted basenames are served.
    @mcp.custom_route("/assets/{name}", methods=["GET"])
    async def asset(request):  # noqa: ANN001, ANN202
        name = request.path_params["name"]
        path = resolve_asset(name)
        if path is None:
            return PlainTextResponse("Not found", status_code=404)
        return FileResponse(path, media_type=ASSET_MEDIA_TYPES[name])

    @mcp.tool(
        annotations=_READ_ONLY.model_copy(update={"title": "Search & filter VeryChic offers"}),
    )
    def verychic_search_offers(
        destination: Annotated[str | None, Field(
            description="Substring matched against each offer's destination AND name, "
            "ignoring case and accents (e.g. 'paris', 'maldives', 'crete' finds "
            "'Crète'). Omit to not filter by destination.",
        )] = None,
        country: Annotated[str | None, Field(
            description="Exact country name as spelled in the (French) catalogue, matched "
            "ignoring case and accents, e.g. 'France', 'Italie', 'Grece' (finds 'Grèce'). "
            "Omit to not filter by country.",
        )] = None,
        max_price: Annotated[float | None, Field(
            description="Inclusive upper bound on the offer price, in EUR. Offers with no "
            "price are excluded when this is set. Omit for no price cap.",
        )] = None,
        min_discount: Annotated[float | None, Field(
            description="Keep only offers whose discount percentage is at least this value "
            "(e.g. 40 for '40% off or more'). Offers with no discount are excluded. Omit "
            "for no discount filter.",
        )] = None,
        min_stars: Annotated[int | None, Field(
            description="Keep only offers with at least this hotel star rating (1-5), parsed "
            "from the offer name. Offers with no detectable rating are excluded. Omit to not "
            "filter by stars.",
        )] = None,
        flights_included: Annotated[bool | None, Field(
            description="Filter on whether flights are part of the offer: true keeps "
            "flight-bearing offers, false keeps hotel-only offers. Omit to not filter.",
        )] = None,
        # Literal[THEME_NAMES] subscripts Literal with a tuple constant: pydantic expands
        # it to the enum at runtime (kept in sync with the mapping, guarded by a test). This
        # form is not standard PEP 586 — a static type-checker would want the names inlined.
        theme: Annotated[Literal[THEME_NAMES] | None, Field(
            description="Keep only offers matching this curated theme, decoded from the "
            "catalogue's thematics tags. One of: " + ", ".join(THEME_NAMES) + ". Omit to "
            "not filter by theme.",
        )] = None,
        near_lat: Annotated[float | None, Field(
            description="Latitude of a search center for proximity search, in decimal "
            "degrees. Must be given together with near_lng. Omit for no geo search.",
        )] = None,
        near_lng: Annotated[float | None, Field(
            description="Longitude of a search center for proximity search, in decimal "
            "degrees. Must be given together with near_lat. Omit for no geo search.",
        )] = None,
        radius_km: Annotated[float | None, Field(
            description="Keep only offers within this many kilometers of the "
            "near_lat/near_lng center. Requires near_lat and near_lng. Omit for no radius.",
        )] = None,
        sort_by: Annotated[
                Literal["discount", "price", "rating", "stars", "distance"] | None, Field(
            description="Sort the results: 'discount' (biggest discount first), 'price' "
            "(cheapest first), 'rating' (best-rated first), 'stars' (most stars first), "
            "'distance' (nearest first, requires near_lat/near_lng). Offers missing the sort "
            "value are placed last. Omit to keep catalogue order.",
        )] = None,
        limit: Annotated[int, Field(
            description="Maximum number of matching offers to return (default 20), applied "
            "after filtering and sorting. No pagination.",
        )] = 20,
    ) -> list[OfferOut]:
        """Search and filter the current VeryChic offers by destination, country, price,
        discount, stars, flights, theme, or proximity — with optional sorting.

        When to use: when you already know roughly what the user wants — a place, a country,
        a budget, a minimum discount or star rating, flights vs hotel-only, a theme (e.g.
        pool, spa, romantic, last_minute), or hotels near a point (near_lat/near_lng, with an
        optional radius_km). To inspect one specific offer in depth use
        `verychic_offer_details`. All filters are optional and combine with AND; call it with
        no filter to browse the full current catalogue in catalogue order.

        Behaviour: read-only and anonymous; rate-limited to about 1 request per second.
        Filtering is done client-side over the live catalogue: `destination` is a
        substring (matched on destination or name), `country` is an exact match — both
        ignore case and accents, so 'grece' matches the catalogue's 'Grèce' —
        `max_price`/`min_discount`/`min_stars` are numeric bounds,
        `flights_included` toggles flight-bearing vs hotel-only, and `theme` matches a curated
        label decoded from the catalogue's thematics tags. Use `sort_by` to order results
        (`discount`, `price`, `rating`, `stars`, or `distance`). Prices are in EUR and text is
        in French; there is no pagination. Returns the first `limit` matches after filtering
        and sorting. "Current" means live offers at call time; the catalogue changes over time.

        Returns a list of offer objects (same `source` + `external_id` pair for use with
        `verychic_offer_details`). Each offer also carries `discount` (percent off, may be
        null), `stars` (1-5, may be null), `price_label` (human-readable price unit, e.g.
        "à partir de par pers. pour 3 nuits" vs "par chambre" — read this before comparing
        prices), `price_with_flights` (EUR, null when not applicable), `flights_included`
        (bool), `rating` (overall guest grade out of 10), `opinion_count` (how many
        reviews that grade rests on — check it before trusting a rating), the per-topic
        grades `rating_location`, `rating_room`, `rating_service`, `rating_food` and
        `rating_public_area` (out of 10, null when unrated), and `themes` (curated theme
        labels decoded from the catalogue's thematics tags, e.g. ["pool", "luxury"]).
        The catalogue carries no reviews, so every grade is null and `opinion_count` is 0
        here; call `verychic_offer_details` on an offer to get its real review data.
        An empty list means no offer matched the filters.

        Proximity search: pass `near_lat` and `near_lng` (decimal degrees, together) to
        compute each offer's `distance_km` from that point; add `radius_km` to keep only
        offers within that distance, and/or `sort_by="distance"` for nearest-first.
        `distance_km` is null when no center is given.
        """
        try:
            offers = api.search_offers(client, destination=destination, country=country,
                                       max_price=max_price, min_discount=min_discount,
                                       min_stars=min_stars, flights_included=flights_included,
                                       theme=theme,
                                       near_lat=near_lat, near_lng=near_lng,
                                       radius_km=radius_km,
                                       sort_by=sort_by, limit=limit)
        except VeryChicError as exc:
            raise _as_tool_error(exc) from exc
        return [_offer_dict(o) for o in offers]

    @mcp.tool(
        annotations=_READ_ONLY.model_copy(
            update={"title": "Get VeryChic offer details & availability"}),
    )
    def verychic_offer_details(
        source: Annotated[str, Field(
            description="The offer's source type, copied verbatim from the `source` field "
            "of a `verychic_search_offers` result. One of "
            "'ORCHESTRA' (a single hotel) or 'ORCHESTRA_TO' (a tour-operator package). "
            "Packages have no per-date availability.",
        )],
        external_id: Annotated[int, Field(
            description="The offer's numeric `external_id`, copied from a "
            "`verychic_search_offers` result. Identifies the offer "
            "together with `source`.",
        )],
        months: Annotated[list[str] | None, Field(
            description="Months to look up check-in availability for, each written "
            "'MM/YYYY' (e.g. ['01/2027', '02/2027']). Use it to look further ahead than "
            "the default window, or to target a season. Omit for roughly the next 5 "
            "months. Has no effect on tour-operator packages, which expose no date "
            "availability.",
        )] = None,
    ) -> OfferDetailsOut:
        """Get full details plus per-date availability and prices for one specific VeryChic offer.

        When to use: after `verychic_search_offers` returned an offer you want to inspect —
        pass that offer's `source` and `external_id` here. You must obtain those two
        identifiers from a search result first; this tool does not search.

        Behaviour: read-only and anonymous; rate-limited to about 1 request per second;
        prices in EUR, text in French. Availability is looked up for roughly the next 5
        months unless `months` names the window to query. For tour-operator packages
        (`source` = 'ORCHESTRA_TO') VeryChic exposes no date-availability endpoint:
        `availabilities` is then empty and `availabilities_supported` is false —
        meaning "not supported", NOT "sold out".

        Returns an object with: `offer` (same fields as a search result, plus `offer_url`),
        `advantages`, `included_added_values`, `non_included_added_values`, `gallery`
        (image URLs), `availabilities` (one entry per check-in date with `date`, `price`,
        `currency`, `nights`, `days`, `departure_city_code`), `availabilities_by_month`
        (one row per month with stock — `month` as 'MM/YYYY', `min_price`, `currency` and
        `dates_available` — in chronological order), `availabilities_supported` (bool), and
        `cheapest_price` (lowest available price, or null when none).

        To answer "which month is cheapest", read `availabilities_by_month` rather than
        scanning `availabilities`: it carries the same answer in a fraction of the size,
        and it stays small when `months` asks for a wide window.
        """
        try:
            details = api.offer_details(client, source, external_id,
                                        channel_version=channel_version, months=months)
        except VeryChicError as exc:
            raise _as_tool_error(exc) from exc
        out = asdict(details)
        out["offer"]["offer_url"] = details.offer.offer_url
        out["cheapest_price"] = details.cheapest_price
        out["availabilities_by_month"] = [asdict(m) for m in details.availabilities_by_month]
        return out

    return mcp


def main(argv: list[str] | None = None) -> int:
    import sys
    transport, host, port = resolve_transport(argv if argv is not None else sys.argv[1:])
    # Only the hosted HTTP deployment logs usage: on stdio the server runs on the
    # user's own machine, where those lines would just be noise in their session.
    mcp = build_server(log_usage=transport == "streamable-http")
    # mcp 2.x moved the transport options off the constructor onto run().
    # Stateless: the tools keep no per-client state, and on Linux the memory of
    # expired sessions is never returned to the OS, so the hosted server grew until it crashed.
    if transport == "streamable-http":
        mcp.run(transport=transport, host=host, port=port, stateless_http=True)
    else:
        mcp.run(transport=transport)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
