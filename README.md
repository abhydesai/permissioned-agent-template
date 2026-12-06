# Permissioned Agent Template

A small project to start from when building a tool-calling agent that acts for a user.
The agent takes on the role of the user it represents and gets permissions accordingly:
which tools it has, and whose records each tool can reach.

The example is an expense assistant for a small company. An employee's agent can list
and submit that employee's expenses. A manager's agent can also approve an expense of
someone who reports to that manager. A finance user's agent can list every expense and
reimburse an approved one.

It is a template, not a finished product. It builds the least that makes the system
work, puts each part that differs between uses behind a swap point, and lists what it
leaves out and where each would attach.

## Status

The check on a tool call, the run, the model client and the example's store,
permission rules and four tools are built, and the tests run them with a scripted
model. The command line is not built yet, and no run against a real model has been
made. `docs/SPEC.md` describes the
whole project, and `docs/work/build-the-template.md` holds the build steps. This README gains the commands and the setup when they exist.

## Change the template

`uv sync` installs the tools, and `uv run lefthook install` sets up the pre-commit
hook. `npm run check` runs the formatter check, the linter, the type checker, the
secrets scan and the tests. It needs Node.js and
[gitleaks](https://github.com/gitleaks/gitleaks) as well as uv. `AGENTS.md` says how to
work in the repo.

## How it works

The permissions are held at four points:

1. The program sets the user for the run. No tool takes the user as an argument that
   the model fills in.
2. The model is shown only the tools of the user's role.
3. Every tool call the model returns is checked against the role's tools again before
   it runs.
4. The tool checks whose records the user can reach.

A refusal goes back to the model as an ordinary tool result. The rules are plain Python
in one file, and the expenses are kept in a SQLite file between one person's run and
the next.

Each part is described in `docs/SPEC.md`.

## Swap points

A swap point is a part with one built choice that someone starting from the template is
likely to replace.

| Swap point | What is built |
|---|---|
| The example | An expense assistant with three roles and four tools |
| The permission rules | Plain Python in one file |
| The store | A SQLite file |
| The model | An OpenAI-compatible server, through the OpenAI SDK |
| The front end | A command line |

What the template leaves out, such as sign-in, a confirmation step before a write and
an agent loop, is listed with where each would attach in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## Files

| File | What it holds |
|---|---|
| `AGENTS.md` | How to work in this repo |
| `docs/SPEC.md` | How the system works, what is built and what is not |
| `docs/spec/types-functions-and-rules.md` | The modules, the types, the functions and the rules the tests check |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `docs/work/build-the-template.md` | The build steps |
| `src/permissioned_agent/` | The general part: the types, the check on a tool call, the run and the model client |
| `src/expense_example/` | The example: the records, the seed data, the store, the permission rules in `policy.py` and the four tools |
| `tests/` | The tests |
| `package.json`, `pyproject.toml`, `lefthook.yml`, `.gitleaks.toml` | The checks and the pre-commit hook |
| `.github/workflows/ci.yaml` | The `check` job, which runs `npm run check` on every push |
| `.ai-code-review.toml` | The settings of `ai-code-review`, which `docs/agents/REVIEW.md` runs by hand |
| `.claude/settings.json` | The hooks for Claude Code: the checks at the end of a turn, and no edits to `.env` |
| `.env.example` | The names of what the agent reads from the environment |
| `CHANGELOG.md` | What changed in each version |
| `LICENSE` | The MIT license |
