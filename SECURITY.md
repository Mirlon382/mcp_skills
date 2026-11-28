# Security policy

## Reporting a vulnerability

Open a [private security advisory](https://github.com/Mirlon382/mcp_skills/security/advisories/new)
rather than a public issue. Expect an answer within a week.

## What this server does and does not protect

The skill folders are content served to whoever connects, so the honest list matters more than a
badge.

- **No authentication ships with it.** An HTTP deployment serves whoever can reach the port. Put it
  behind a gateway, a VPN or your platform's auth proxy, or add a FastMCP auth provider before you
  expose it. `stdio` has no network surface at all.
- **Every served file is readable by every caller.** `skill_read_file` and `resources/read` return
  exactly what is on disk. Never put a token, a private URL or customer data in a skill folder:
  there is no per-skill access control, and the Skills extension exists precisely so a host can
  offer a skill without an install step.
- **Only the configured folders are reachable.** A requested file path is looked up in the published
  skill's file map, never joined onto a filesystem path, so `../../etc/passwd` is a `NOT_FOUND`.
  Skills are snapshotted at startup with symlinks rejected, so a link planted after the scan cannot
  reach outside the folder either.
- **`ALLOWED_HOSTS` defaults to `["*"]`** and logs a warning at startup: it accepts any `Host`
  header. Set the real hostname before publishing.
- **Rate limiting is per process and in memory.** Two replicas allow twice the traffic and a restart
  resets the counters.
- **`mask_error_details=True` is deliberate.** Only `AppToolError` text is public, so never put a
  token, an internal URL or a stack trace in a tool's error message.
- **`SKILLS_RELOAD=true` reads the disk on every request.** It is a development switch; a broken
  folder is logged and the last valid catalog keeps serving, but a deploy is still the update
  mechanism.

## Scope

Vulnerabilities in this server's own code (path handling, middleware order, host/origin protection,
the error contract, the container image) are in scope. The content of a skill is the responsibility
of whoever publishes it; a weakness in a third-party script a skill points to is not.
