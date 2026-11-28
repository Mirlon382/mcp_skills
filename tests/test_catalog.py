"""The catalog: frontmatter parsing, the body tools return, and how search ranks."""

from pathlib import Path

from fastmcp import Skill

from mcpskills.catalog import SkillCatalog, SkillEntry, SkillFileInfo, build_entry, read_tags, search, strip_frontmatter
from mcpskills.server import create_provider

from .conftest import settings_for, write_skills


def test_the_frontmatter_is_removed_and_the_body_kept() -> None:
    body = strip_frontmatter("---\nname: x\ndescription: y\n---\n\n# Title\n\nText.\n")

    assert body == "# Title\n\nText."


def test_a_body_without_frontmatter_is_returned_untouched() -> None:
    assert strip_frontmatter("# Title\n") == "# Title"


def test_tags_are_read_from_a_comma_separated_metadata_string() -> None:
    assert read_tags({"metadata": {"tags": "Python, review , python"}}) == ("python", "review")


def test_tags_are_read_from_a_yaml_list_too() -> None:
    assert read_tags({"tags": ["Release", "Writing"]}) == ("release", "writing")


def test_no_tags_is_an_empty_tuple() -> None:
    assert read_tags({"description": "no tags here"}) == ()
    assert read_tags({"metadata": {"tags": 42}}) == ()


async def test_the_catalog_reads_the_provider_it_is_given(tmp_path: Path) -> None:
    """One source of truth: the catalog never scans the folder itself."""
    root = write_skills(tmp_path / "skills")
    catalog = SkillCatalog(create_provider(settings_for(root)))

    entries = await catalog.entries()

    assert [entry.name for entry in entries] == ["python-review", "release-notes"]
    assert await catalog.get("release-notes") == await catalog.get("writing/release-notes")


def test_an_entry_separates_the_instructions_from_the_supporting_files() -> None:
    skill = Skill.from_files(
        {
            "SKILL.md": "---\nname: demo\ndescription: Demo.\n---\n\n# Body\n",
            "REF.md": "reference\n",
        }
    )

    entry = build_entry("demo", skill)

    assert entry.uri == "skill://demo/SKILL.md"
    assert entry.instructions == "# Body"
    assert entry.files == (SkillFileInfo(path="REF.md", size_bytes=len("reference\n")),)
    assert entry.total_bytes == len("reference\n")


def test_the_skill_value_is_kept_so_a_tool_never_re_reads_the_disk(tmp_path: Path) -> None:
    root = write_skills(tmp_path / "skills")
    entry: SkillEntry = build_entry("python-review", Skill.from_directory(root / "python-review"))

    assert entry.skill.files["CHECKLIST.md"].startswith(b"# Checklist")


def test_ranking_puts_a_name_match_above_a_description_match_above_a_body_match() -> None:
    def entry(name: str, description: str, body: str) -> SkillEntry:
        skill = Skill.from_files(
            {"SKILL.md": f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n"},
        )
        return build_entry(name, skill)

    entries = [
        entry("notes", "Unrelated description.", "Somewhere in this body the word zephyr appears."),
        entry("changelog", "Write a zephyr from merged commits.", "# Steps\n\nNothing here."),
        entry("zephyr", "Unrelated description.", "# Steps\n\nNothing here."),
    ]

    hits = search(entries, "zephyr")

    assert [hit.entry.name for hit in hits] == ["zephyr", "changelog", "notes"]
    assert [hit.matched_in for hit in hits] == ["name", "description", "instructions"]


def test_a_phrase_match_is_worth_more_than_the_same_words_apart() -> None:
    def entry(name: str, description: str) -> SkillEntry:
        return build_entry(
            name,
            Skill.from_files({"SKILL.md": f"---\nname: {name}\ndescription: {description}\n---\n\n# x\n"}),
        )

    apart = entry("notes", "Release one thing, then note another.")
    together = entry("notes-two", "Write release notes for a version.")

    hits = search([apart, together], "release notes")

    assert hits[0].entry.name == "notes-two"
