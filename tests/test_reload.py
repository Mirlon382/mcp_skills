"""`SKILLS_RELOAD` decides whether an edit reaches a connected client."""

from fastmcp import Client


async def test_a_deployed_server_serves_the_skills_it_started_with(server, skills_root) -> None:
    (skills_root / "python-review" / "SKILL.md").write_text(
        "---\nname: python-review\ndescription: Edited after startup.\n---\n\n# Edited\n"
    )

    async with Client(server) as client:
        result = await client.call_tool("skill_load", {"skill": "python-review"})

    assert result.data.description.startswith("Review Python changes")


async def test_a_reloading_server_sees_the_edit_without_a_restart(reloading_server, skills_root) -> None:
    (skills_root / "python-review" / "SKILL.md").write_text(
        "---\nname: python-review\ndescription: Edited after startup.\n---\n\n# Edited\n"
    )

    async with Client(reloading_server) as client:
        result = await client.call_tool("skill_load", {"skill": "python-review"})

    assert result.data.description == "Edited after startup."
    assert result.data.instructions == "# Edited"


async def test_a_broken_edit_keeps_the_last_good_catalog(reloading_server, skills_root) -> None:
    """Mid-edit is the normal state of a reloading folder, so a broken file must not empty it."""
    (skills_root / "python-review" / "SKILL.md").write_text("---\nname: python-review\n---\n\n# No description\n")

    async with Client(reloading_server) as client:
        result = await client.call_tool("skills_list", {})

    assert {skill.name for skill in result.data.skills} == {"python-review", "release-notes"}
