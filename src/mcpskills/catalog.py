"""The skill index: the served folders, shaped for listing, searching and loading.

The skills themselves are FastMCP `Skill` values, and `SkillsDirectoryProvider` is what serves them
as `skill://` resources and `skills/list` entries. This module does not re-scan anything: it reads
the provider's own catalog (`load_skills()`), so a tool and a resource can never disagree about
what is published or what a file contains.

What it adds is the shape a model needs: tags, a body with the frontmatter stripped, a size for
every supporting file, and a search that answers with why a skill matched.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from fastmcp import Skill
from fastmcp.skills.provider import SkillCatalogProvider

from .errors import AppToolError, ErrorCode

# The YAML block a spec-compliant SKILL.md opens with. Removed from the body a tool returns: the
# model has `name` and `description` as fields already, and repeating them as prose costs tokens.
FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n.*?\r?\n---[ \t]*\r?\n?", re.DOTALL)

# Words that appear in every description ("use when..."), so scoring them would rank every skill
# the same. Deliberately short: a stopword list that is too long starts hiding real matches.
STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "how",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "use",
        "when",
        "with",
    }
)

TOKEN = re.compile(r"[a-z0-9]+")
SNIPPET_MAX_CHARS = 240

SKILL_FILE = "SKILL.md"


@dataclass(frozen=True)
class SkillFileInfo:
    """One supporting file: everything except `SKILL.md`, which is the instructions."""

    path: str
    size_bytes: int


@dataclass(frozen=True)
class SkillEntry:
    """One skill as the tools see it: metadata, body, and the files it points to."""

    name: str
    # Path below the served folder. Equals `name` unless the skill sits in a subfolder.
    path: str
    description: str
    tags: tuple[str, ...]
    # The SKILL.md body without the YAML frontmatter. This is the "level 2" content.
    instructions: str
    files: tuple[SkillFileInfo, ...]
    skill: Skill

    @property
    def uri(self) -> str:
        """The resource URI a client reads the whole skill from."""
        return f"skill://{self.path}/{SKILL_FILE}"

    @property
    def total_bytes(self) -> int:
        return sum(file.size_bytes for file in self.files)


def strip_frontmatter(text: str) -> str:
    """The SKILL.md body, with the YAML header removed and surrounding blank lines trimmed."""
    return FRONTMATTER.sub("", text, count=1).strip("\r\n")


def read_tags(frontmatter: Mapping[str, Any]) -> tuple[str, ...]:
    """Tags, from `tags:` or from `metadata: {tags: ...}` in the frontmatter.

    The Agent Skills spec only allows strings inside `metadata`, so the canonical spelling is
    `metadata: {tags: "review, python"}`. A YAML list is accepted because it is what people write
    first, and FastMCP warns about it without failing.
    """
    raw: Any = frontmatter.get("tags")
    if raw is None:
        metadata = frontmatter.get("metadata")
        if isinstance(metadata, Mapping):
            raw = metadata.get("tags")
    if isinstance(raw, str):
        parts: Iterable[Any] = re.split(r"[,\s]+", raw)
    elif isinstance(raw, list | tuple | set):
        parts = raw
    else:
        return ()
    return tuple(dict.fromkeys(str(part).strip().lower() for part in parts if str(part).strip()))


def build_entry(path: str, skill: Skill) -> SkillEntry:
    """Turn a provider catalog row into the shape the tools return."""
    body = skill.files[SKILL_FILE].decode("utf-8", errors="replace")
    files = tuple(
        SkillFileInfo(path=name, size_bytes=len(content))
        for name, content in sorted(skill.files.items())
        if name != SKILL_FILE
    )
    return SkillEntry(
        name=skill.name,
        path=path,
        description=skill.description,
        tags=read_tags(skill.frontmatter.model_dump()),
        instructions=strip_frontmatter(body),
        files=files,
        skill=skill,
    )


def tokens(text: str) -> list[str]:
    """Lowercase word tokens, stopwords removed."""
    return [word for word in TOKEN.findall(text.lower()) if word not in STOPWORDS]


class SkillCatalog:
    """The skills the server serves, read from the provider that publishes them.

    One instance lives in the lifespan. When `reload` is off the entries are built once and never
    change, which is what makes a deployment the only way to publish a new skill.
    """

    def __init__(self, provider: SkillCatalogProvider, *, reload: bool = False) -> None:
        self._provider = provider
        self._reload = reload
        self._entries: tuple[SkillEntry, ...] | None = None

    async def entries(self) -> tuple[SkillEntry, ...]:
        """Every served skill, sorted by path. Cached unless the server is reloading."""
        if self._reload or self._entries is None:
            served = await self._provider.load_skills()
            skills: Mapping[str, Skill] = served if isinstance(served, Mapping) else {s.name: s for s in served}
            self._entries = tuple(build_entry(path, skill) for path, skill in sorted(skills.items()))
        return self._entries

    async def get(self, name: str) -> SkillEntry:
        """One skill by name, or by the path it is served under.

        The message on a miss lists what is available: a model that guessed a name can retry
        without another listing call.
        """
        entries = await self.entries()
        for entry in entries:
            if name in (entry.name, entry.path):
                return entry
        available = ", ".join(f"`{entry.name}`" for entry in entries) or "none"
        raise AppToolError(
            ErrorCode.NOT_FOUND,
            f"No skill is named `skill={name!r}`. Call `skills_list` to see every skill; available now: {available}.",
        )

    def all_tags(self, entries: tuple[SkillEntry, ...]) -> list[str]:
        """Every tag once, sorted: what `skills_list` can be filtered by."""
        return sorted({tag for entry in entries for tag in entry.tags})


@dataclass(frozen=True)
class SkillHit:
    """One ranked search result, and the evidence behind its rank."""

    entry: SkillEntry
    score: float
    matched_in: str
    snippet: str


def search(entries: Iterable[SkillEntry], query: str, *, tag: str | None = None, limit: int = 10) -> list[SkillHit]:
    """Rank skills against a query, returning the best matches first.

    The weights are the point of the function: a name match means the skill was asked for by name,
    a description match means it claims relevance, and a body match only means the words appear
    somewhere in its instructions.
    """
    wanted = tokens(query)
    if not wanted:
        raise AppToolError(
            ErrorCode.INVALID_INPUT,
            f"`query={query!r}` holds no searchable word. Pass what you are trying to do, "
            "for example `query='write release notes'`.",
        )

    scored: list[SkillHit] = []
    for entry in entries:
        if tag is not None and tag.lower() not in entry.tags:
            continue
        name_text = entry.name.replace("-", " ").lower()
        description_text = entry.description.lower()
        body_text = entry.instructions.lower()

        score = 0.0
        matched_in = "instructions"
        for word in wanted:
            if word in name_text:
                score += 6.0
                matched_in = "name"
            elif word in description_text:
                score += 3.0
                if matched_in != "name":
                    matched_in = "description"
            elif word in body_text:
                # Capped: a long skill that repeats a word is not more relevant than one that
                # names it in the description.
                score += min(body_text.count(word), 3)
        # A phrase hit is worth more than the same words scattered: "release notes" as written.
        if query.lower() in name_text:
            score += 4.0
        elif query.lower() in description_text:
            score += 2.0

        if score > 0:
            scored.append(SkillHit(entry=entry, score=score, matched_in=matched_in, snippet=snippet(entry, wanted)))

    scored.sort(key=lambda hit: (-hit.score, hit.entry.name))
    return scored[:limit]


def snippet(entry: SkillEntry, wanted: list[str]) -> str:
    """The first line of the skill that contains a query word, else its description."""
    for line in entry.instructions.splitlines():
        stripped = line.strip()
        if stripped and any(word in stripped.lower() for word in wanted):
            return stripped[:SNIPPET_MAX_CHARS]
    return entry.description[:SNIPPET_MAX_CHARS]
