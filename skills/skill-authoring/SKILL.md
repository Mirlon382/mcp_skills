---
name: skill-authoring
description: Write or fix an Agent Skill so it triggers reliably — SKILL.md structure, frontmatter, progressive disclosure, and the checks that catch a skill an agent will never load.
license: MIT
metadata:
  tags: "skills, authoring, documentation"
---

# Authoring an Agent Skill

A skill is a folder with a `SKILL.md` at its root. The folder name, the `name` in the frontmatter,
and the way it is served must agree, or the server refuses to start.

## The three levels

A skill is read in stages, and each stage is paid for only when it is reached:

1. **Metadata** — `name` and `description` from the frontmatter. Always in the agent's context, so
   it must be short and specific.
2. **Instructions** — the `SKILL.md` body. Loaded when the description matches the task.
3. **Resources** — everything else in the folder: references, templates, scripts. Read one file at
   a time, and only when the instructions say to.

Design for level 1: the body may be long, but the description is one or two sentences.

## Frontmatter

```yaml
---
name: release-notes          # lowercase letters, digits, hyphens; equals the folder name
description: Write release notes from merged pull requests. Use when the user asks for release notes, a changelog, or "what shipped".
license: MIT                 # optional
metadata:                    # optional, string values only
  tags: "release, git, writing"
---
```

The description carries two jobs in one sentence pair: **what** the skill does, and **when** to
reach for it. An agent matches its task against this text, so "Use when …" is the part that makes
the skill fire. `tags` is this server's convention, not part of the spec: a comma-separated string
inside `metadata`, which `skills_list` can filter on.

## Writing the body

- Start with what the work is, then the procedure, in the order it is executed.
- One instruction per step, imperative, no preamble. The reader is an agent that has already
  decided to follow you.
- Point at files instead of pasting them: `Read REFERENCE.md before naming a version.`
- Put anything deterministic in `scripts/` and call it out: a script's code never enters context,
  only its output does.
- Do not restate what the tools' own descriptions say. Say what only this skill knows.

## Checks before publishing

1. `folder name == frontmatter name`, lowercase and hyphens.
2. `description` names both what it does and when to use it.
3. Every file the body mentions exists, at the path it is spelled with.
4. No secrets, tokens or internal URLs in any file: every served file is readable by any caller.
5. `uv run python scripts/validate_skills.py` — validates each served folder without starting the
   server.

A skill that fails any of these is worse than a missing skill: an agent loads it, trusts it, and
does the wrong thing confidently.
