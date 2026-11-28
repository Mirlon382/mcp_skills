---
name: release-notes
description: Write release notes or a changelog from merged pull requests. Use when the user asks what shipped, wants a changelog, or needs a summary of changes between two tags.
license: MIT
metadata:
  tags: "release, git, writing"
---

# Release notes

Turn merged pull requests into notes a user can read, grouped by what changed for them.

## Procedure

1. Get the range. Default to the last tag: `git describe --tags --abbrev=0`, then
   `git log <tag>..HEAD --merges --pretty='%s%n%b'`.
2. Keep only what a user would notice. Skip chores, version bumps, CI and internal refactors.
3. Group into **Highlights**, **Features**, **Fixes**, **Breaking changes**. Omit an empty group
   rather than writing "none".
4. Write one line per change: what changed, then why it matters. Link the PR number.
5. Read `TEMPLATE.md` for the exact skeleton, and `STYLE.md` before writing the first line.

## Rules

- Never invent a change that is not in the log, and never describe a fix as a feature.
- A breaking change leads the notes, in its own section, with the migration step.
- If the range holds nothing user-visible, say exactly that in one sentence.
