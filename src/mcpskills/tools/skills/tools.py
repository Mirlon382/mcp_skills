"""The four read-only tools that make the published skills usable by any client.

Skills are already served as `skill://` resources, and clients that speak the Skills extension get
`skills/list` for free. Plenty of clients speak neither, and a model driving one of those can only
see tools -- so the same catalog is exposed as tools, in the three levels the Agent Skills spec
describes: metadata, instructions, then one supporting file at a time.

Every tool here only reads. Nothing in this server writes to the folders it serves.
"""

from fastmcp.dependencies import Depends

from ...catalog import SkillCatalog, search
from ...errors import AppToolError, ErrorCode
from ...models.skills import (
    OptionalTag,
    SearchLimit,
    SearchQuery,
    SkillFileContent,
    SkillFileEntry,
    SkillFilePath,
    SkillIndex,
    SkillInstructions,
    SkillMatch,
    SkillMatches,
    SkillName,
    SkillSummary,
)
from ...settings import Settings
from ...utils.dependencies import get_catalog, get_settings


async def skills_list(tag: OptionalTag = None, catalog: SkillCatalog = Depends(get_catalog)) -> SkillIndex:
    """List every published skill as metadata: name, description, tags, and its resource URI.

    Call this first, and pick from the descriptions: they say when a skill applies, so read them
    against what you are doing rather than against the names. `tags` in the answer holds every tag
    in use, which is what the optional `tag` argument filters on. This only reads.

    It returns an empty list, not an error, when a tag matches nothing.
    """
    entries = await catalog.entries()
    selected = entries if tag is None else tuple(entry for entry in entries if tag.strip().lower() in entry.tags)
    return SkillIndex(
        skills=[
            SkillSummary(
                name=entry.name,
                description=entry.description,
                tags=list(entry.tags),
                uri=entry.uri,
                path=entry.path,
                file_count=len(entry.files),
            )
            for entry in selected
        ],
        count=len(selected),
        tags=catalog.all_tags(entries),
    )


async def skill_search(
    query: SearchQuery,
    tag: OptionalTag = None,
    limit: SearchLimit = 10,
    catalog: SkillCatalog = Depends(get_catalog),
) -> SkillMatches:
    """Find skills matching a task description, best first, with the line that matched.

    Use this when you know what you are trying to do but not which skill covers it. Search looks at
    names, descriptions and the instructions themselves, and reports where each match came from:
    a `name` match beats a `description` match beats `instructions`. Load the best match with
    `skill_load`; do not load several at once. This only reads.
    """
    hits = search(await catalog.entries(), query, tag=tag.strip().lower() if tag else None, limit=limit)
    return SkillMatches(
        query=query,
        matches=[
            SkillMatch(
                name=hit.entry.name,
                description=hit.entry.description,
                tags=list(hit.entry.tags),
                score=hit.score,
                matched_in=hit.matched_in,
                snippet=hit.snippet,
            )
            for hit in hits
        ],
        count=len(hits),
    )


async def skill_load(skill: SkillName, catalog: SkillCatalog = Depends(get_catalog)) -> SkillInstructions:
    """Load one skill's instructions, with the files it says to read next.

    This is the "level 2" content: the whole SKILL.md body, frontmatter removed. Once it is loaded,
    follow it -- the instructions are the skill, and they describe the work better than this tool
    can. `files` lists the supporting material by path, each one readable with `skill_read_file`.
    This only reads, and loading a skill changes nothing on the server.
    """
    entry = await catalog.get(skill)
    return SkillInstructions(
        name=entry.name,
        description=entry.description,
        tags=list(entry.tags),
        uri=entry.uri,
        instructions=entry.instructions,
        files=[SkillFileEntry(path=file.path, size_bytes=file.size_bytes) for file in entry.files],
        total_bytes=entry.total_bytes,
    )


async def skill_read_file(
    skill: SkillName,
    path: SkillFilePath,
    catalog: SkillCatalog = Depends(get_catalog),
    settings: Settings = Depends(get_settings),
) -> SkillFileContent:
    """Read one supporting file of a skill you have already loaded.

    This is the "level 3" content: a reference document, a template, a script. Pass a path exactly
    as `skill_load` listed it -- nothing outside the skill folder is reachable. Read only what the
    instructions point to; every file you load sits in the context for the rest of the conversation.
    Files larger than the server's limit come back truncated with `truncated=true`, so read them in
    a different way rather than assuming the start is the whole file. This only reads.
    """
    entry = await catalog.get(skill)
    content = entry.skill.files.get(path)
    if content is None:
        available = ", ".join(f"`{file.path}`" for file in entry.files) or "this skill has no supporting files"
        raise AppToolError(
            ErrorCode.NOT_FOUND,
            f"Skill `{entry.name}` has no file at `path={path!r}`. Available: {available}. "
            "Call `skill_load` to see the list as it is published.",
        )

    limit = settings.skill_file_max_bytes
    truncated = len(content) > limit
    return SkillFileContent(
        skill=entry.name,
        path=path,
        # Cut at the byte limit, then decode leniently: a multi-byte character split by the cut
        # becomes a replacement character instead of raising, which is better than no content.
        content=content[:limit].decode("utf-8", errors="replace"),
        size_bytes=len(content),
        truncated=truncated,
    )
