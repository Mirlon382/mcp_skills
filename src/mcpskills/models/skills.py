"""Schemas for the skills tools.

Inputs are `Annotated` aliases so the description and the examples travel with the type, and every
tool answers with a `BaseModel` rather than a dict: FastMCP derives the output schema from it, and
each field's description is what the model reads when it decides how to use a result.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

# ----------------------------------------------------------------------------------------------------------------------
# Tool parameters ------------------------------------------------------------------------------------------------------
# ----------------------------------------------------------------------------------------------------------------------

SkillName = Annotated[
    str,
    Field(
        description=(
            "Skill name exactly as `skills_list` reported it, such as 'skill-authoring' — not the "
            "description, not a question."
        ),
        examples=["skill-authoring"],
        min_length=1,
        max_length=64,
    ),
]

SearchQuery = Annotated[
    str,
    Field(
        description=(
            "What you are trying to do, in a few words: 'write release notes', 'review a pull request'. "
            "A task description finds more than a tool name."
        ),
        examples=["write release notes"],
        min_length=2,
        max_length=200,
    ),
]

OptionalTag = Annotated[
    str | None,
    Field(
        description="Only consider skills carrying this tag, such as 'python'. Omit for every skill.",
        examples=["python"],
    ),
]

SearchLimit = Annotated[
    int,
    Field(description="Maximum number of matches to return, between 1 and 50.", ge=1, le=50),
]

SkillFilePath = Annotated[
    str,
    Field(
        description=(
            "Path of one supporting file, relative to the skill folder and exactly as "
            "`skill_load` listed it — for example 'REFERENCE.md' or 'scripts/check.py'."
        ),
        examples=["REFERENCE.md"],
        min_length=1,
        max_length=512,
    ),
]

# ----------------------------------------------------------------------------------------------------------------------
# Result models --------------------------------------------------------------------------------------------------------
# ----------------------------------------------------------------------------------------------------------------------


class SkillSummary(BaseModel):
    """One skill, metadata only — the "level 1" view an agent scans before loading anything."""

    name: str = Field(description="Skill name to pass to `skill_load`.")
    description: str = Field(description="What the skill does and when to use it.")
    tags: list[str] = Field(description="Tags the skill can be filtered by.")
    uri: str = Field(description="Resource URI of its SKILL.md, readable by a client with resources.")
    path: str = Field(description="Path the skill is served under, which differs from its name in a subfolder.")
    file_count: int = Field(description="Number of supporting files, not counting SKILL.md.")


class SkillIndex(BaseModel):
    """What `skills_list` returns: the catalog as metadata, plus the tags it can be filtered by."""

    skills: list[SkillSummary] = Field(description="Every served skill, sorted by name.")
    count: int = Field(description="How many skills are listed.")
    tags: list[str] = Field(description="Every tag in use, sorted: pass one to `skills_list` to narrow it down.")


class SkillMatch(BaseModel):
    """One search result, with the reason it matched."""

    name: str = Field(description="Skill name to pass to `skill_load`.")
    description: str = Field(description="What the skill does and when to use it.")
    tags: list[str] = Field(description="Tags the skill carries.")
    score: float = Field(description="Relevance score; higher is a better match. Compare, do not interpret.")
    matched_in: Literal["name", "description", "instructions"] = Field(
        description="Where the query matched: a name hit is the strongest signal."
    )
    snippet: str = Field(description="The line of the skill that matched, or its description.")


class SkillMatches(BaseModel):
    """What `skill_search` returns. An empty match list is a result, not an error."""

    query: str = Field(description="The query as it was searched.")
    matches: list[SkillMatch] = Field(description="Best matches first.")
    count: int = Field(description="How many matches are returned.")


class SkillFileEntry(BaseModel):
    """One supporting file a loaded skill points to."""

    path: str = Field(description="Path to pass to `skill_read_file`.")
    size_bytes: int = Field(description="File size in bytes, so a caller can decide before reading it.")


class SkillInstructions(BaseModel):
    """What `skill_load` returns: the instructions themselves, and the files they may mention."""

    name: str = Field(description="The skill's name.")
    description: str = Field(description="What the skill does and when to use it.")
    tags: list[str] = Field(description="Tags the skill carries.")
    uri: str = Field(description="Resource URI of the whole skill, for a client with resources.")
    instructions: str = Field(description="The SKILL.md body, frontmatter removed: follow it now.")
    files: list[SkillFileEntry] = Field(description="Supporting files, readable one at a time with `skill_read_file`.")
    total_bytes: int = Field(description="Total size of those supporting files.")


class SkillFileContent(BaseModel):
    """What `skill_read_file` returns: one supporting file."""

    skill: str = Field(description="The skill the file belongs to.")
    path: str = Field(description="Path of the file inside the skill.")
    content: str = Field(description="The file's text.")
    size_bytes: int = Field(description="Size of the whole file in bytes.")
    truncated: bool = Field(
        description="True when the file is larger than the server's limit and `content` holds only its start."
    )
