# Tech stack

The main technology choices for this repo: one line per choice, saying what it is and why
it was chosen, for example the language and framework of the frontend and of the backend,
the database, and where the app is hosted. The dependency files list every package, so
this file lists only the choices a change should not go against. The test, lint and format
tools are in `docs/agents/CHECKS.md`.

Update it in the same change that adds or replaces a choice.

## Choices

- Python 3.12.
- The OpenAI SDK for Python, calling the Chat Completions API. It is the client a
  production caller uses, and it takes another server's address in place of OpenAI's.
- No agent framework. The step between the model returning a tool call and the tool
  running is what the template shows, so it is one function of the project's own.
- Pydantic for the tools' arguments. One class gives the schema the model is shown and
  validates the arguments the model returns.
- SQLite, through `sqlite3` from the standard library, as the store. It needs nothing
  running, and two tables need no ORM.
- Typer for the command line, with Rich for its tables.
- The permission rules are plain Python in one file. No policy engine.
- `uv` to run the commands and the tests. It is the Python tool in
  `docs/agents/CHECKS.md`.
- pytest, `ruff` and `ty` for the checks, as `docs/agents/CHECKS.md` gives for a Python
  backend. This repo has no frontend, so it sets up only that half. `pytest-socket`
  turns network access off in the tests.
- `npm run check` to run the checks, with `lefthook` for the pre-commit hook, as
  `docs/agents/CHECKS.md` names them. Node.js is needed for the checks only.
