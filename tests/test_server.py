"""End-to-end over the real protocol: what the server publishes, beyond the tools."""

from fastmcp import Client
from fastmcp.skills import SkillsClientExtension


async def test_the_tools_are_registered_with_their_schemas(server) -> None:
    async with Client(server) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}

    assert set(tools) == {"skills_list", "skill_search", "skill_load", "skill_read_file"}
    # A Depends parameter never reaches the input schema: the model only sees real arguments.
    assert list(tools["skills_list"].input_schema["properties"]) == ["tag"]
    assert list(tools["skill_search"].input_schema["properties"]) == ["query", "tag", "limit"]
    assert list(tools["skill_load"].input_schema["properties"]) == ["skill"]
    assert list(tools["skill_read_file"].input_schema["properties"]) == ["skill", "path"]
    for tool in tools.values():
        assert tool.description  # the docstring is the description the model reads


async def test_every_tool_is_read_only(server) -> None:
    """A wrong `readOnlyHint` costs a confirmation prompt or a silent write: this server has neither."""
    async with Client(server) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}

    for tool in tools.values():
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False


async def test_the_skills_are_served_as_resources_without_any_tool(server) -> None:
    """A client that speaks only resources needs nothing else: the folder is the API."""
    async with Client(server) as client:
        resources = {str(resource.uri) for resource in await client.list_resources()}
        body = await client.read_resource("skill://writing/release-notes/SKILL.md")
        manifest = await client.read_resource("skill://writing/release-notes/_manifest")

    assert "skill://writing/release-notes/SKILL.md" in resources
    assert "skill://python-review/CHECKLIST.md" in resources
    assert body[0].text.startswith("---\nname: release-notes")
    assert '"skill": "release-notes"' in manifest[0].text


async def test_a_skills_extension_client_lists_the_catalog(server) -> None:
    """The experimental `skills/list` extension: discovery without reading a single file."""
    client = Client(server, extensions=[SkillsClientExtension()])

    async with client:
        entries = await client.list_skills()
        skill = await client.read_skill("skill://writing/release-notes/SKILL.md")

    assert {entry.frontmatter.name for entry in entries} == {"python-review", "release-notes"}
    assert sorted(skill.files) == ["SKILL.md", "TEMPLATE.md"]
    # read_skill verifies every file against the manifest it advertised.
    assert skill.description.startswith("Write release notes")


async def test_an_empty_folder_serves_an_empty_catalog(tmp_path) -> None:
    """No skill is a valid deployment: the server starts, and says so honestly."""
    from mcpskills.server import create_mcp

    from .conftest import settings_for

    server = create_mcp(settings_for(tmp_path / "empty"))
    async with Client(server) as client:
        result = await client.call_tool("skills_list", {})

    assert result.data.count == 0
    assert result.data.tags == []
