# Changelog

What changed in each version of the template, for someone who started from an earlier
one. Add an entry when a change is one a user of the template would notice.

A version is named by its date and is a git tag of the same name. A second version on
the same day adds a number, as in `2026-12-04.1`.

## Unreleased

- A code of conduct, a contributing guide, a security policy, issue forms and a pull
  request template, from agent-repo-template 2026-12-13.

## 2026-12-17

- The check on a tool call now also asks whose records the call reaches, before the
  tool runs. A tool is one of three kinds, `ToolOnOneRecord`, `ToolOnManyRecords` or
  `ToolOnNoRecord`, and names how its records are loaded and the rules for them.
  `Tool` is now the name for any of the three and no longer a class, so a project
  started from an earlier version rewrites each `Tool(...)` as one of the kinds. The
  refusals and their messages are unchanged.
- An "At scale" section in `docs/SPEC.md`, with a short one in the README: what
  breaks first as the agent grows, the sign of it, and where each fix attaches.
## 2026-12-06

- The check on a tool call: a call runs only when the user's role has the tool and the
  arguments fit the tool's type.
- The expense example: the records, the seed data, the SQLite store, the permission
  rules in `policy.py` and the four tools.
- `run_agent`, which runs one message for one user with at most one tool call, and a
  model client for an OpenAI-compatible server.
- The command line `permissioned-agent`, with `reset-store`, `chat`, `call-tool` and
  `show-store`.
- The check validates a tool's arguments as JSON, so a value the schema shows as a
  string, such as a date, is accepted.
