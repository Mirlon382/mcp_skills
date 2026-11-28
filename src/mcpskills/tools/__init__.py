"""Tool registration entrypoint.

The only place that knows about the MCP server. Every tool is a plain function with no
registration wrapper, so a tool becomes visible -- and stays invisible -- in exactly one list.

Annotations travel with the registration, not the function: they tell the client whether a call
reads or writes, and a wrong `readOnlyHint` is worse than none, so set them per tool.
"""

from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from ..settings import Settings
from .skills.tools import skill_load, skill_read_file, skill_search, skills_list

# Read-only: the tool answers a question and changes nothing, so a client may call it freely and
# skip its confirmation prompt. Every tool this server publishes is one of these -- the skills live
# on disk and are deployed, never written to over MCP.
READ_ONLY = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    openWorldHint=False,
    idempotentHint=True,
)


def register_tools(mcp: FastMCP, settings: Settings) -> None:
    """Register every tool the server exposes.

    `settings` is here so a tool group can be switched on by configuration; register a tool only
    when its flag is on. An unregistered tool is the one kind of "disabled" the protocol
    guarantees, unlike tag or visibility filtering, which a later call can undo.
    """

    mcp.tool(skills_list, annotations=READ_ONLY)
    mcp.tool(skill_search, annotations=READ_ONLY)
    mcp.tool(skill_load, annotations=READ_ONLY)
    mcp.tool(skill_read_file, annotations=READ_ONLY)
