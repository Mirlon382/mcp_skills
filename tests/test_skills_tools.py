"""The four tools over the real protocol: what an agent gets for listing, searching and loading."""

from fastmcp import Client


async def test_listing_returns_metadata_for_every_skill(server) -> None:
    async with Client(server) as client:
        result = await client.call_tool("skills_list", {})

    listed = {skill.name: skill for skill in result.data.skills}
    assert set(listed) == {"python-review", "release-notes"}
    assert listed["release-notes"].uri == "skill://writing/release-notes/SKILL.md"
    assert listed["release-notes"].path == "writing/release-notes"
    assert listed["release-notes"].tags == ["writing", "release"]
    assert listed["python-review"].file_count == 2
    assert result.data.count == 2
    # Every tag in use, so a caller can discover what it may filter on.
    assert result.data.tags == ["python", "release", "review", "writing"]


async def test_a_tag_filter_narrows_the_listing_and_an_unknown_tag_is_empty(server) -> None:
    async with Client(server) as client:
        python_only = await client.call_tool("skills_list", {"tag": "python"})
        nothing = await client.call_tool("skills_list", {"tag": "fortran"}, raise_on_error=False)

    assert [skill.name for skill in python_only.data.skills] == ["python-review"]
    # An empty result is a result: the caller's tag simply matched nothing.
    assert nothing.is_error is False
    assert nothing.data.count == 0


async def test_search_finds_a_skill_by_what_it_does(server) -> None:
    async with Client(server) as client:
        result = await client.call_tool("skill_search", {"query": "write a changelog"})

    assert result.data.count == 1
    best = result.data.matches[0]
    assert best.name == "release-notes"
    assert best.matched_in == "description"
    assert best.snippet


async def test_a_name_match_reports_where_it_matched(server) -> None:
    async with Client(server) as client:
        result = await client.call_tool("skill_search", {"query": "review"})

    assert [match.name for match in result.data.matches] == ["python-review"]
    assert result.data.matches[0].matched_in == "name"
    assert result.data.matches[0].score > 0


async def test_a_query_with_no_searchable_word_is_refused(server) -> None:
    async with Client(server) as client:
        result = await client.call_tool("skill_search", {"query": "!!!"}, raise_on_error=False)

    assert result.is_error
    assert "[INVALID_INPUT]" in result.content[0].text
    assert "query=" in result.content[0].text


async def test_loading_returns_the_body_without_the_frontmatter(server) -> None:
    async with Client(server) as client:
        result = await client.call_tool("skill_load", {"skill": "release-notes"})

    instructions = result.data.instructions
    assert instructions.startswith("# Release notes")
    assert "---" not in instructions
    assert result.data.description.startswith("Write release notes")
    assert [file.path for file in result.data.files] == ["TEMPLATE.md"]
    assert result.data.total_bytes == len("## Highlights\n\n## Fixes\n")


async def test_a_skill_can_be_loaded_by_the_path_it_is_served_under(server) -> None:
    async with Client(server) as client:
        result = await client.call_tool("skill_load", {"skill": "writing/release-notes"})

    assert result.data.name == "release-notes"


async def test_an_unknown_skill_names_what_is_available(server) -> None:
    async with Client(server) as client:
        result = await client.call_tool("skill_load", {"skill": "deploy"}, raise_on_error=False)

    text = result.content[0].text
    assert "[NOT_FOUND]" in text
    assert "skill='deploy'" in text
    # The model can retry from the message alone, without a second listing call.
    assert "release-notes" in text
    assert "python-review" in text


async def test_a_supporting_file_is_read_on_demand(server) -> None:
    async with Client(server) as client:
        result = await client.call_tool("skill_read_file", {"skill": "python-review", "path": "CHECKLIST.md"})

    assert result.data.content.startswith("# Checklist")
    assert result.data.size_bytes == len(result.data.content)
    assert result.data.truncated is False


async def test_a_nested_file_path_works(server) -> None:
    async with Client(server) as client:
        result = await client.call_tool("skill_read_file", {"skill": "python-review", "path": "scripts/check.py"})

    assert result.data.content == "print('checked')\n"


async def test_a_file_outside_the_skill_is_not_found(server) -> None:
    async with Client(server) as client:
        traversal = await client.call_tool(
            "skill_read_file", {"skill": "python-review", "path": "../../../etc/passwd"}, raise_on_error=False
        )
        unknown = await client.call_tool(
            "skill_read_file", {"skill": "python-review", "path": "MISSING.md"}, raise_on_error=False
        )

    for result in (traversal, unknown):
        assert result.is_error
        assert "[NOT_FOUND]" in result.content[0].text
    # The message lists what may be read, which is also what stops a caller guessing again.
    assert "CHECKLIST.md" in unknown.content[0].text


async def test_a_file_longer_than_the_limit_is_truncated_and_says_so(make_server, skills_root) -> None:
    (skills_root / "python-review" / "BIG.md").write_text("x" * 500)
    limited = make_server(skill_file_max_bytes=100)

    async with Client(limited) as client:
        result = await client.call_tool("skill_read_file", {"skill": "python-review", "path": "BIG.md"})

    assert result.data.truncated is True
    assert result.data.size_bytes == 500
    assert result.data.content == "x" * 100
