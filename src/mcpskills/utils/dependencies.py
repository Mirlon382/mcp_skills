"""The dependencies a tool asks for, resolved by FastMCP before the tool runs.

Both read what the lifespan created. A tool never imports the server, never rebuilds a catalog and
never touches a module-level global: that is what keeps one process serving one immutable view of
the skills it was deployed with.
"""

from fastmcp.dependencies import CurrentContext
from fastmcp.server.context import Context

from ..catalog import SkillCatalog
from ..settings import Settings


def get_catalog(ctx: Context = CurrentContext()) -> SkillCatalog:
    """The catalog the lifespan built."""
    return ctx.lifespan_context["catalog"]


def get_settings(ctx: Context = CurrentContext()) -> Settings:
    """The settings the server was started with."""
    return ctx.lifespan_context["settings"]
