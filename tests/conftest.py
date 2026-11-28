"""Shared test scaffolding.

Every test talks to a real FastMCP app over the real protocol (`fastmcp.Client`). What is fake is
the skills folder: it is created per test in `tmp_path`, so a test can add, edit or break a skill
without touching the two this repository serves.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from mcpskills.server import create_mcp
from mcpskills.settings import Settings

# One skill at the root, one in a subfolder: the second one proves the served path and the skill
# name are allowed to differ, which is what `skill://writing/release-notes/SKILL.md` looks like.
SKILLS = {
    "python-review": {
        "SKILL.md": """---
name: python-review
description: Review Python changes for correctness and style. Use when asked for a code review.
metadata:
  tags: "python, review"
---

# Python review

Read the diff first, then the tests, then the rest of the module.

1. Check the tests actually fail without the change.
2. Check the error handling: every raised error must say what to fix.

Read CHECKLIST.md before commenting.
""",
        "CHECKLIST.md": "# Checklist\n\n- [ ] Tests fail without the change\n- [ ] No bare except\n",
        "scripts/check.py": "print('checked')\n",
    },
    "writing/release-notes": {
        "SKILL.md": """---
name: release-notes
description: Write release notes or a changelog from merged pull requests. Use when asked what shipped.
license: MIT
metadata:
  tags: "writing, release"
---

# Release notes

Group merged pull requests by what changed for the user.

1. Get the range from the last tag.
2. Read TEMPLATE.md for the skeleton.
""",
        "TEMPLATE.md": "## Highlights\n\n## Fixes\n",
    },
}


def write_skills(root: Path) -> Path:
    """Materialise `SKILLS` under `root`, one folder per skill, exactly as they are on disk."""
    for path, files in SKILLS.items():
        for name, content in files.items():
            target = root / path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
    return root


def settings_for(root: Path, **overrides: object) -> Settings:
    """Settings pointed at one folder, with `.env` disabled so the developer's file cannot leak in."""
    return Settings(_env_file=None, skills_dirs=[str(root)], **overrides)


@pytest.fixture
def skills_root(tmp_path: Path) -> Path:
    """A folder holding the two test skills, ready to be served."""
    return write_skills(tmp_path / "skills")


@pytest.fixture
def make_server(skills_root: Path) -> Callable[..., object]:
    """Build the production app against `skills_root`, with any settings overridden.

    A test that needs a different limit or reloading calls this instead of editing the fixtures:
    the provider scans when it is constructed, so the settings must be known before the server is.
    """

    def build(**overrides: object) -> object:
        return create_mcp(settings_for(skills_root, **overrides))

    return build


@pytest.fixture
def server(make_server) -> object:
    """The production app, serving `skills_root`."""
    return make_server()


@pytest.fixture
def reloading_server(make_server) -> object:
    """The same app with `SKILLS_RELOAD=true`: every request re-reads the folder."""
    return make_server(skills_reload=True)
