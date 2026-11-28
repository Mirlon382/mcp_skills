"""Entrypoint: builds the settings, the skill provider and the MCP application, then serves it.

Two transports, one command: `MCP_TRANSPORT=http` (the default) serves Streamable HTTP on `/mcp`;
`MCP_TRANSPORT=stdio` runs the same tools over pipes, for a client that launches the process.

The skills are not registered here. `SkillsDirectoryProvider` publishes them as `skill://` resources
and as `skills/list` entries, so any client can read them without knowing a single tool name; the
tools in `tools/` exist for the clients that can only see tools.
"""

import logging
from textwrap import dedent

import uvicorn
from fastmcp import FastMCP
from fastmcp.server.lifespan import Lifespan
from fastmcp.server.middleware.error_handling import ErrorHandlingMiddleware
from fastmcp.server.middleware.logging import LoggingMiddleware
from fastmcp.server.middleware.rate_limiting import SlidingWindowRateLimitingMiddleware
from fastmcp.server.middleware.timing import TimingMiddleware
from fastmcp.skills.provider import SkillCatalogProvider, SkillsDirectoryProvider

from .lifespan import build_lifespan
from .logging import build_logging_config, configure_logging
from .settings import Settings, load_settings
from .tools import register_tools
from .utils.client_host import resolve_client_host

settings = load_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)

# Sent to the client in the handshake. Only what belongs to no single skill: the order to use the
# tools in, and what a skill is. Keep this text true for whatever set of skills is deployed.
INSTRUCTIONS = dedent("""
    This server publishes Agent Skills. Use them in this order:

    1. `skills_list` to see every skill's name, description and tags -- or `skill_search` when you
       know the task but not the skill. Both are cheap, read-only, and change nothing.
    2. `skill_load` once a description matches what you are doing. It returns that skill's
       instructions: follow them, they describe the work better than any tool description can.
    3. `skill_read_file` only for a file the loaded instructions point to, one at a time.

    A skill is not a tool. Loading one does not perform the task; it tells you how the task is
    done here, with the tools you already have.

    A failed call answers with a message that begins with an error code in brackets: read the
    text, fix the argument it names, and only then call again.
""").strip()


def create_provider(app_settings: Settings) -> SkillCatalogProvider:
    """The one catalog every resource and every tool reads from.

    Building it is also the validation: a folder whose SKILL.md breaks the Agent Skills spec
    raises here, with a message naming the fix, so the server never starts quietly missing a skill.
    """
    return SkillsDirectoryProvider(app_settings.skills_dirs, reload=app_settings.skills_reload)


def create_mcp(
    app_settings: Settings,
    provider: SkillCatalogProvider | None = None,
    lifespan: Lifespan | None = None,
) -> FastMCP:
    """Build the application.

    Tests pass their own provider and lifespan so they can serve a temporary folder; production
    passes nothing and gets the configured folders, opened once.
    """
    skills = provider if provider is not None else create_provider(app_settings)

    server = FastMCP(
        app_settings.mcp_name,
        instructions=INSTRUCTIONS,
        # Only AppToolError messages reach the caller; anything else is a bug and is replaced
        # by a generic message.
        mask_error_details=True,
        providers=[skills],
        lifespan=lifespan if lifespan is not None else build_lifespan(app_settings, skills),
    )

    register_tools(server, app_settings)

    # Order matters: error handling first so it sees the whole chain, logging last so it records
    # what ran. Each middleware logs under its own `fastmcp.*` logger; set levels there to tune the
    # output.
    server.add_middleware(
        # include_traceback puts the original cause in the server log, which is the only place it
        # is recoverable. transform_errors would promote our ToolErrors to JSON-RPC protocol errors
        # labelled "Internal error", losing is_error and the message the caller is meant to act on.
        ErrorHandlingMiddleware(
            transform_errors=False,
            include_traceback=True,
        ),
    )
    server.add_middleware(
        SlidingWindowRateLimitingMiddleware(
            max_requests=app_settings.rate_limit_max_requests,
            window_minutes=app_settings.rate_limit_window_minutes,
            get_client_id=resolve_client_host,
        ),
    )
    server.add_middleware(TimingMiddleware())
    server.add_middleware(LoggingMiddleware())
    return server


mcp = create_mcp(settings)

if settings.mcp_transport == "http" and settings.allowed_hosts == ["*"]:
    logger.warning("allowed_hosts is ['*']. Set ALLOWED_HOSTS before exposing the server publicly.")

# Enforced rather than "auto": this server is published under a real hostname, so it should check
# the one it was reached by instead of leaving the decision to a heuristic. Kept at module level so
# `uvicorn mcpskills.server:app` serves it too.
app = mcp.http_app(
    host_origin_protection=True,
    allowed_hosts=settings.allowed_hosts,
    allowed_origins=settings.allowed_origins,
)


def main() -> None:
    if settings.mcp_transport == "stdio":
        # The client owns the process: no port, no host guard, and no banner on the pipe.
        mcp.run(transport="stdio", show_banner=False)
        return

    uvicorn.run(
        app,
        host=settings.mcp_host,
        port=settings.mcp_port,
        proxy_headers=True,
        forwarded_allow_ips=settings.trusted_proxy_hosts,
        log_config=build_logging_config(settings.log_level),
    )


if __name__ == "__main__":
    main()
