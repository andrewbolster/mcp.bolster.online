#!/usr/bin/env python3
"""
Andrew Bolster MCP Resources Server

This MCP server provides curated resources and links about Andrew Bolster,
a Northern Ireland-based technology researcher, data scientist, and community builder.
"""

import contextlib
import os
import re
from datetime import datetime
from typing import Annotated
from urllib.parse import urlsplit, urlunsplit

import httpx
from defusedxml import (
    ElementTree as ET,  # noqa: N817 — matches stdlib's own ET convention
)
from fastmcp import Context, FastMCP
from fastmcp.server.auth.providers.github import GitHubProvider
from fastmcp.server.dependencies import get_access_token
from fastmcp.server.middleware import AuthMiddleware
from fastmcp.server.middleware.authorization import AuthContext
from mcp.types import ToolAnnotations
from starlette.applications import Starlette
from starlette.middleware import Middleware as StarletteMiddleware
from starlette.middleware.cors import CORSMiddleware
from starlette.routing import Mount

from availability import AvailabilityNotConfiguredError, get_availability
from facts_tools import register_fact_tools
from validation_middleware import ToolValidationErrorMiddleware

# Initialize the MCP server
mcp = FastMCP(
    name="Andrew Bolster Resources",
    instructions="""
        This server provides curated resources and links about Andrew Bolster,
        including his professional background, research interests, community involvement,
        and key projects like Farset Labs. Use these resources to learn about Andrew's
        work in data science, AI research, autonomous systems, and technology community building.
    """,
    middleware=[ToolValidationErrorMiddleware()],
)


@mcp.resource("resource://andrew-bolster/personal-website")
def get_personal_website() -> str:
    """Andrew Bolster's main personal website and blog."""
    return """# Andrew Bolster - Personal Website

**URL:** https://andrewbolster.info/

Andrew Bolster's main personal website featuring:
- Professional background and current role as Senior R&D Manager (Data Science) at Black Duck Software
- Technical blog with posts on AI, machine learning, autonomous systems, and software development
- Research interests including generative AI, software development, and autonomous systems
- Personal projects and community involvement

Key sections:
- Resume and professional experience
- Blog posts on technical topics
- About page with background information
"""


@mcp.resource("resource://andrew-bolster/professional-profile")
def get_professional_profile() -> str:
    """Andrew Bolster's professional background and current roles."""
    return """# Andrew Bolster - Professional Profile

## Current Roles
- **Head of Data Science** at Black Duck Software
- **Director and Treasurer** at BSides Belfast
- **Director** at Northern Ireland Open Government Network

## Background
- PhD Research at University of Liverpool (Anglo-French Defence Programme)
- Former Data Scientist at AlertLogic, Sensum Co
- Specializes in AI/ML productionisation, cybersecurity, and trust frameworks
- Extensive experience in enterprise AI adoption and LLM governance

## Key Areas of Expertise
- AI/LLM Productionisation and Governance
- Data Science and Machine Learning Operations (MLOps/LLMOps)
- Generative AI and AI Ethics
- Cybersecurity AI Applications
- Data Governance and Privacy
- Enterprise AI Strategy and Implementation

## Leadership Experience
- Managing cross-functional data science teams
- Leading AI tools review board and approval processes
- Establishing data mobility standards and governance frameworks
- "Data Tzar" for enterprise data privacy and cataloging

## Academic Achievements
- Queen's University Belfast TG Christie Award
- Queen's University Belfast Linggard Prize
- IET Excellence Grant for Academic Progress and STEM outreach
- Fellow of the Royal Statistical Society
"""


@mcp.resource("resource://andrew-bolster/farset-labs")
def get_farset_labs() -> str:
    """Information about Farset Labs, Northern Ireland's first hackerspace co-founded by Andrew Bolster."""
    return """# Farset Labs - Belfast Hackerspace

**Founding Director:** Andrew Bolster

Farset Labs is Northern Ireland's first hackerspace, established in January 2012 and located in Weavers Court Business Park, Belfast.

## Key Information
- **Website:** https://www.farsetlabs.org.uk/
- **Location:** Sandy Row, Belfast
- **Founded:** January 2012
- **Status:** First collaborative technology space in Northern Ireland

## Mission
A collaborative hub for technology professionals and enthusiasts in Belfast and Northern Ireland, providing:
- Workspace for technology projects
- Community events and workshops
- Networking opportunities for the local tech community
- Support for STEM education and outreach

## Andrew's Role
As founding director, Andrew has been instrumental in building Farset Labs as a community hub while ensuring the organization remains true to its core values and mission.
"""


@mcp.resource("resource://andrew-bolster/social-media")
def get_social_media() -> str:
    """Andrew Bolster's social media and professional networking profiles."""
    return """# Andrew Bolster - Social Media & Professional Networks

## Primary Professional Profiles
- **LinkedIn:** https://www.linkedin.com/in/andrewbolster/
- **GitHub:** https://github.com/andrewbolster
- **X (Twitter):** https://x.com/bolster
- **Personal Website:** https://andrewbolster.info/
- **Email:** andrew@bolster.online
- **Phone:** +447783249547

## Professional Activities & Presence
- **Thought Leadership:** Regular expert commentary in Forbes, DarkReading, SecurityBuzz, Computer Weekly
- **Technical Blogging:** Active blog at andrewbolster.info with 15+ years of technical content
- **Conference Speaking:** TEDx, NIDC, Dublin Tech Summit, BelTech, PyConIE
- **Academic Engagement:** Guest lectures at University of Ulster MSc Data Analytics
- **Open Source:** Active contributor to various projects, especially in data science and security

## Conference Speaking & Media
- **TEDx Belfast:** "Dr Strange Sub or How I learned to stop worrying and accept Emergence"
- **Recent Speaking:** Dublin Tech Summit 2025, Northern Ireland Developers Conference
- **Media Appearances:** Regular interviews and commentary on AI, cybersecurity, and technology trends
- **International Representation:** Trade delegations representing Northern Ireland tech community
- **Community Events:** BSides Belfast, InfoSec NI, PyBelfast, BLUG

## Online Presence
- **Blog RSS Feed:** https://feeds.feedburner.com/ofpenguinsandcoffee
- **Professional Resume:** https://andrewbolster.info/resume/
- **Current Status:** https://andrewbolster.info/now/
"""


@mcp.resource("resource://andrew-bolster/research-interests")
def get_research_interests() -> str:
    """Andrew Bolster's research interests and academic focus areas."""
    return """# Andrew Bolster - Research Interests

## Current Focus Areas
- **Generative AI** impact on software development
- **AI/Machine Learning** methodologies and ethics
- **Experience injection** for Large Language Models
- **AIOps** maturity models and implementation

## Academic Background
- **PhD Research:** Cyber-security and autonomous underwater vehicles at Queen's University Belfast
- **Specialization:** Trust frameworks in insecure network environments
- **Previous Research:** Distributed systems and behavior-based control systems

## Technical Interests
- Autonomous systems and robotics
- Software engineering best practices
- CUDA programming and high-performance computing
- Network security and trust mechanisms
- Data science and machine learning applications

## Publications and Writing
- Regular technical blog posts at andrewbolster.info
- Academic publications in autonomous systems and cybersecurity
- Community articles and opinion pieces on technology innovation
"""


@mcp.resource("resource://andrew-bolster/community-involvement")
def get_community_involvement() -> str:
    """Andrew Bolster's community involvement and organizational roles."""
    return """# Andrew Bolster - Community Involvement

## Current Organizational Roles
- **Director and Treasurer:** BSides Belfast CIC (Information Security Conference) - organizing BSides Belfast 2025
- **Director:** Northern Ireland Open Government Network
- **Active Member:** InfoSec NI - seeking attendees and supporters

## Recent Leadership Transitions
- **Former Founding Director:** Farset Labs (Belfast Hackerspace, 2011-2024) - stepped down in 2024 after 13 years of leadership
- Continuing to support Farset Labs as community member and advocate

## Current Community Needs & Initiatives
- **BSides Belfast 2025:** Actively seeking sponsors for Northern Ireland's premier information security conference
- **InfoSec NI:** Growing the cybersecurity community and seeking new attendees
- **Farset Labs:** Encouraging ongoing community support and donations for Belfast's hackerspace

## Community Activities
- **Thought Leadership:** Regular expert commentary in Forbes, DarkReading, and cybersecurity publications
- **Education:** Guest lectures at University of Ulster MSc Data Analytics program
- **Mentorship:** Supporting emerging technology and cybersecurity professionals
- **Public Speaking:** Regular appearances at tech conferences, AI summits, and industry events
- **Policy Engagement:** Contributing to AI governance and Northern Ireland innovation strategy

## Recognition and Awards
- Fellow of the Royal Statistical Society
- Queen's University Belfast TG Christie Award (most promising incoming research student)
- Queen's University Belfast Linggard Prize (best Masters project in Communication Engineering)
- IET Excellence Grant for Academic Progress and STEM outreach activities

## Community Impact
Andrew has been instrumental in building Northern Ireland's technology ecosystem over 13+ years, particularly through:
- Co-founding and scaling Farset Labs as Northern Ireland's first hackerspace
- Establishing Belfast as a recognized hub for cybersecurity expertise through BSides Belfast
- Representing NI tech community internationally at conferences and trade delegations
- Promoting AI governance and ethical technology adoption in enterprise environments
- Supporting diversity and inclusion in technology through mentorship and outreach
"""


@mcp.resource("resource://andrew-bolster/technical-blog")
def get_technical_blog() -> str:
    """Information about Andrew Bolster's technical blog and writing."""
    return """# Andrew Bolster - Technical Blog

**Blog URL:** https://andrewbolster.info/blog/

Andrew maintains an active technical blog covering a wide range of topics in technology, research, and innovation.

## Recent Blog Topics
- Generative AI and its impact on software development
- Machine learning methodologies and best practices
- Autonomous systems and robotics
- Software engineering techniques
- Data science workflows and tools
- Technology policy and innovation strategy

## Writing Style and Focus
- Practical, hands-on technical tutorials
- Research insights and academic perspectives
- Industry analysis and commentary
- Community building and technology advocacy
- Open source software and tools

## Notable Series
- PhD diary entries during research
- Technology setup and configuration guides
- Analysis of Northern Ireland's innovation landscape
- Reviews of technical books and resources

The blog serves as both a technical resource and a window into Andrew's thinking on current technology trends and challenges.
"""


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False))
async def send_contact_message(
    message: Annotated[str, "The message content to send to Andrew"],
    sender: Annotated[str, "Name or identifier of the person sending the message"],
    ctx: Context,
) -> str:
    """Send a message to Andrew Bolster for professional inquiries or collaboration requests."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    await ctx.info(f"Contact message received from {sender} ({len(message)} chars)")

    # Placeholder — will be replaced with actual email integration
    return f"""Message received and queued for delivery to Andrew Bolster.

Message from: {sender}
Timestamp: {timestamp}
Length: {len(message)} characters

Note: This is currently a placeholder implementation. The message has been logged but not yet delivered via email. Email integration will be added in a future update."""


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
async def check_availability(
    ctx: Context,
    start_date: Annotated[str | None, "Start date in YYYY-MM-DD format (defaults to today)"] = None,
    days_ahead: Annotated[int, "Number of days to check ahead"] = 7,
) -> str:
    """Check Andrew Bolster's availability, merged across his calendars.

    Callers authenticated via /auth/mcp see which calendar and event title
    is behind each busy/tentative block. Everyone else — including
    anonymous callers on the public /mcp endpoint — sees only plain
    free/busy/tentative time ranges, with no calendar source or event
    content.
    """
    token = get_access_token()
    # This tool is mounted on both mcp (public, no auth) and mcp_auth
    # (GitHub-authenticated, gated by require_allowed_login on
    # GITHUB_ALLOWED_LOGINS). A non-None token here means AuthMiddleware
    # already confirmed the caller's login is on that allowlist before this
    # tool ever ran — no need to re-check the login against anything.
    is_owner = token is not None

    await ctx.info(f"Checking availability from {start_date or 'today'} for {days_ahead} days (detailed={is_owner})")

    try:
        return await get_availability(start_date=start_date, days_ahead=days_ahead, detailed=is_owner)
    except AvailabilityNotConfiguredError as e:
        await ctx.warning(f"Availability not configured: {e}")
        return "Availability checking isn't configured on this server yet. Please contact directly."
    except httpx.HTTPError as e:
        await ctx.warning(f"HTTP error fetching calendar: {e}")
        return f"Error fetching calendar data: {e}. Please try again later or contact directly."
    except Exception as e:
        await ctx.warning(f"Unexpected error in check_availability: {e}")
        return f"Error processing calendar information: {e}. Please contact directly for availability."


class BlogPost(dict):  # type: ignore[type-arg]
    """A single blog post with title, date, url, and summary fields."""


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
async def get_recent_blog_posts(
    ctx: Context,
    limit: Annotated[int, "Number of recent posts to return (1-10)"] = 5,
) -> list[BlogPost]:
    """Fetch recent blog posts from Andrew Bolster's RSS feed."""
    limit = min(max(1, limit), 10)
    await ctx.info(f"Fetching {limit} recent blog posts from RSS feed")

    try:
        rss_url = "https://feeds.feedburner.com/ofpenguinsandcoffee"
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(rss_url)
            response.raise_for_status()

        root = ET.fromstring(response.content)
        channel = root.find("channel")
        if channel is None:
            await ctx.warning("RSS feed has no channel element")
            return []

        items = channel.findall("item")
        if not items:
            await ctx.warning("RSS feed channel has no items")
            return []

        posts: list[BlogPost] = []
        for item in items[:limit]:
            title_elem = item.find("title")
            link_elem = item.find("link")
            description_elem = item.find("description")
            pub_date_elem = item.find("pubDate")

            title = (title_elem.text or "No title") if title_elem is not None else "No title"
            link = (link_elem.text or "") if link_elem is not None else ""
            description = (description_elem.text or "") if description_elem is not None else ""
            pub_date = (pub_date_elem.text or "") if pub_date_elem is not None else ""

            # Strip HTML tags and truncate
            description = re.sub(r"<[^>]+>", "", description).strip()
            if len(description) > 500:
                description = description[:497] + "..."

            posts.append(BlogPost(title=title, date=pub_date, url=link, summary=description))

        await ctx.info(f"Returning {len(posts)} posts")
        return posts

    except httpx.HTTPError as e:
        await ctx.warning(f"HTTP error fetching RSS feed: {e}")
        return []
    except ET.ParseError as e:
        await ctx.warning(f"RSS feed parse error: {e}")
        return []
    except Exception as e:
        await ctx.warning(f"Unexpected error in get_recent_blog_posts: {e}")
        return []


SITE_DOMAIN = "andrewbolster.info"
MAX_PAGE_CHARS = 50_000


def _site_markdown_url(url: str) -> str:
    """Convert a page URL to its markdown-alternate URL.

    Hugo publishes a `text/markdown` alternate (frontmatter + body, internal
    links already relativized) for every blog post and most static pages
    (about, now, ideas, archives, resume, ...) at `<page-url>/index.md` —
    confirmed live across content from 2010 through 2026. A handful of page
    types don't get one (list/taxonomy pages like /tags/) and 404 instead;
    the caller handles that gracefully rather than this function trying to
    predict it. Restricting to exactly SITE_DOMAIN (no subdomain match, no
    other host) is what keeps this tool from becoming a general-purpose URL
    fetcher.

    Raises:
        ValueError: If url isn't an http(s) URL on SITE_DOMAIN.
    """
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or parsed.hostname != SITE_DOMAIN:
        raise ValueError(f"only https://{SITE_DOMAIN} URLs are supported, got: {url!r}")
    path = parsed.path if parsed.path.endswith("/") else parsed.path + "/"
    return urlunsplit(("https", SITE_DOMAIN, path + "index.md", "", ""))


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
async def get_page_content(
    ctx: Context,
    url: Annotated[str, "A page URL on andrewbolster.info, e.g. from get_recent_blog_posts' results"],
) -> str:
    """Fetch the full content of one andrewbolster.info page, as markdown.

    Works for blog posts and most static pages (About, Now, Ideas, Archives,
    Resume, ...). Only works for URLs on andrewbolster.info —
    get_recent_blog_posts only returns summaries; use this tool for the full
    text of a specific post or page.
    """
    try:
        markdown_url = _site_markdown_url(url)
    except ValueError as e:
        await ctx.warning(str(e))
        return f"Can't fetch that URL: {e}"

    await ctx.info(f"Fetching page content from {markdown_url}")
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(markdown_url)
            response.raise_for_status()
    except httpx.HTTPStatusError as e:
        await ctx.warning(f"Page not found: {e}")
        return f"Couldn't find that page (HTTP {e.response.status_code})."
    except httpx.HTTPError as e:
        await ctx.warning(f"HTTP error fetching page: {e}")
        return f"Error fetching page content: {e}"

    text = response.text
    if len(text) > MAX_PAGE_CHARS:
        text = text[:MAX_PAGE_CHARS] + "\n\n... (truncated)"
    return text


try:
    from bolster.cli import cli as _bolster_cli

    from click_mcp import register_click_commands

    # ``rss read`` fetches any URL the caller names (and follows redirects), so it is not offered as a tool.
    register_click_commands(mcp, _bolster_cli, prefix="bolster", exclude={"list-sources", "rss read"})
except ImportError:
    pass


def require_allowed_login(ctx: AuthContext) -> bool:
    """Restrict every mounted tool/resource to logins in GITHUB_ALLOWED_LOGINS.

    GitHubProvider authenticates any GitHub account; this is the separate
    check for *which* accounts. Empty/unset GITHUB_ALLOWED_LOGINS allows no
    one, rather than everyone, so a misconfigured host fails closed.
    """
    if ctx.token is None:
        return False
    allowed = {login.strip() for login in os.environ.get("GITHUB_ALLOWED_LOGINS", "").split(",") if login.strip()}
    return ctx.token.claims.get("login") in allowed


# mcp_auth exposes exactly the same tools/resources as mcp, live via mount()
# rather than redefined — nothing here can drift from the public server.
# Auth-scoped tools (memory, private data) are added to mcp_auth later.
#
# base_url is the bare origin, and http_app(path="/auth/mcp") below tells
# FastMCP the full external path directly, rather than base_url carrying
# "/auth/mcp" *and* an outer Starlette Mount("/auth/mcp", ...) adding it
# again. FastMCP's own resource-URL computation (auth.py's
# _get_resource_url) appends its own `path` on top of base_url — with the
# old double-prefixed shape that always produced a trailing slash on the
# declared OAuth "resource" identifier (".../auth/mcp/") no matter what was
# configured, which real MCP clients then rejected: they compute their own
# "requested resource" from whatever URL a user typed (usually without a
# trailing slash) and require an exact prefix match against what the server
# declares. With the path owned in one place, the declared resource is
# exactly "https://mcp.bolster.online/auth/mcp" — no slash, matching how
# anyone would naturally type it. It also collapses the OAuth issuer to the
# site root, so RFC 8414 discovery is the plain, single-candidate form
# instead of the path-aware-with-fallback form — simpler, and avoids an
# unmatched-route discovery probe entirely rather than just handling it.
mcp_auth = FastMCP(
    name="Andrew Bolster Resources (auth)",
    auth=GitHubProvider(
        client_id=os.environ.get("GITHUB_CLIENT_ID", ""),
        client_secret=os.environ.get("GITHUB_CLIENT_SECRET", ""),
        base_url="https://mcp.bolster.online",
    ),
    middleware=[AuthMiddleware(auth=require_allowed_login), ToolValidationErrorMiddleware()],
)
mcp_auth.mount(mcp, namespace=None)


@mcp_auth.tool(annotations=ToolAnnotations(readOnlyHint=True))
async def whoami() -> str:
    """Report the authenticated GitHub identity making this request."""
    token = get_access_token()
    if token is None:
        return "Not authenticated."
    login = token.claims.get("login", "unknown")
    name = token.claims.get("name")
    return f"Signed in as {login}" + (f" ({name})" if name else "")


register_fact_tools(mcp_auth)


# Deployed via uvicorn (`uvicorn app:app`), not `fastmcp run`, since the
# latter only knows how to serve a single bare FastMCP object and this repo
# now needs two, composed under one ASGI app. nginx already proxies both
# paths to this one process unchanged.
_mcp_http_app = mcp.http_app(path="/")
_mcp_auth_http_app = mcp_auth.http_app(path="/auth/mcp")


@contextlib.asynccontextmanager
async def _combined_lifespan(starlette_app: Starlette):
    # Each http_app() owns its own StreamableHTTPSessionManager task group;
    # skipping either lifespan surfaces as a 500 ("Task group is not
    # initialized") on first request to that mount, not at startup.
    async with _mcp_http_app.lifespan(starlette_app), _mcp_auth_http_app.lifespan(starlette_app):
        yield


# _mcp_auth_http_app already owns its full external paths (/auth/mcp for
# the MCP endpoint, /authorize, /token, /register, /auth/callback, /consent,
# /.well-known/* — all root-relative, since base_url is the bare origin
# above), so it's mounted at "/" rather than wrapped in another prefix.
# /mcp must be listed first: Starlette tries routes in order, and a root
# mount would otherwise swallow it. CORSMiddleware guards against a
# now-mostly-theoretical unmatched-route discovery probe still returning a
# CORS-header-less 404, which real browsers (unlike curl or Node) treat as
# a hard failure rather than a normal 4xx to fall back from.
app = Starlette(
    routes=[
        Mount("/mcp", app=_mcp_http_app),
        Mount("/", app=_mcp_auth_http_app),
    ],
    middleware=[
        StarletteMiddleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["*"],
            # Browser clients can only read response headers listed here:
            # the session id to continue an MCP session, and WWW-Authenticate
            # for the OAuth discovery hint on a 401.
            expose_headers=["mcp-session-id", "www-authenticate"],
        )
    ],
    lifespan=_combined_lifespan,
)


if __name__ == "__main__":
    mcp.run()
