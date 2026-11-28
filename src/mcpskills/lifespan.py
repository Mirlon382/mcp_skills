"""Process-wide resources: opened once at startup, closed once at shutdown.

The skill catalog is built here and reached by every tool through `utils.dependencies`. Building it
in the lifespan rather than inside a tool is what makes `SKILLS_RELOAD=false` mean what it says:
one scan, one immutable view of the served folders, shared by every request.
"""

from collections.abc import AsyncIterator

from fastmcp import FastMCP
from fastmcp.server.lifespan import Lifespan, lifespan
from fastmcp.skills.provider import SkillCatalogProvider

from .catalog import SkillCatalog
from .settings import Settings


def build_lifespan(settings: Settings, provider: SkillCatalogProvider) -> Lifespan:
    """Build the lifespan over the same provider the server publishes skills through.

    Whatever is yielded here is reachable from a tool as `ctx.lifespan_context["name"]`; keep the
    keys stable, they are the contract between this file and every tool.
    """

    @lifespan
    async def _lifespan(_server: FastMCP) -> AsyncIterator[dict[str, object]]:
        catalog = SkillCatalog(provider, reload=settings.skills_reload)
        yield {"catalog": catalog, "settings": settings}

    return _lifespan
