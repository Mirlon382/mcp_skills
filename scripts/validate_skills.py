"""Validate every skill folder without starting the server.

Usage, from the repository root:

    uv run python scripts/validate_skills.py            # validates SKILLS_DIRS, default ./skills
    uv run python scripts/validate_skills.py path/to/a path/to/b

This is the same `Skill.from_directory` call the server makes at startup, run where you can iterate
without a port or a client. It reports every problem at once instead of the first one, and exits
non-zero so CI fails on a folder an agent could never load.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastmcp import Skill  # noqa: E402

from mcpskills.settings import Settings  # noqa: E402


def skill_folders(root: Path) -> list[Path]:
    """Every folder below `root` that holds a SKILL.md, skipping hidden and nested folders."""
    found: list[Path] = []
    for folder in sorted(root.rglob("SKILL.md")):
        if any(part.startswith(".") for part in folder.relative_to(root).parts):
            continue
        found.append(folder.parent)
    return found


def validate(folder: Path) -> str | None:
    """None when the folder is a valid skill, otherwise the reason it is not."""
    try:
        skill = Skill.from_directory(folder)
    except (OSError, ValueError) as exc:
        return str(exc).splitlines()[0] if str(exc) else type(exc).__name__
    if skill.name != folder.name:
        return f"folder name must match its SKILL.md name {skill.name!r}"
    return None


def main(argv: list[str]) -> int:
    roots = [Path(path) for path in argv] or [Path(path) for path in Settings(_env_file=None).skills_dirs]
    checked = broken = 0
    for root in roots:
        if not root.is_dir():
            print(f"error: {root} is not a directory", file=sys.stderr)
            return 2
        for folder in skill_folders(root):
            checked += 1
            problem = validate(folder)
            if problem is None:
                print(f"ok    {folder}")
            else:
                broken += 1
                print(f"FAIL  {folder}: {problem}", file=sys.stderr)

    print(f"\n{checked - broken}/{checked} skill folder(s) valid")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
