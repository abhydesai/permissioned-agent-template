# Build the template

Status: in progress

## What and why

Build what `docs/SPEC.md` and `docs/spec/types-functions-and-rules.md` describe.
Nothing exists yet beyond the documents.

## Spec

`docs/SPEC.md` and `docs/spec/types-functions-and-rules.md`. The rule numbers below are
the ones in the second file.

## Plan

Each step ends with `npm run check` passing. Each stage is one pull request, with a
review before its merge.

Stage 1

- [x] 1. Checks, hooks and CI as `docs/agents/CHECKS.md` describes, for the Python half
      only, with the agent hooks for Claude Code. Proof: `npm run check` passes on a
      placeholder module and test, and the `check` job passes on GitHub. Then delete
      `docs/agents/START.md` and "Starting a new project" from `AGENTS.md`.

Stage 2

- [x] 2. `tool_types.py`, `agent_definition.py` and `check_and_run_tool_call.py`.
      Proof: rules 2 and 12 for the outcome's shape, with a made-up definition of two
      roles written in the test, and rule 20.
- [x] 3. `records.py`, `expense_store.py` and `seed_data.py`. Proof: rules 17 for the
      store and 18.

Stage 3

- [x] 4. `policy.py`, `expense_tools.py` and `define_expense_agent.py`. Proof: rules 3
      to 11, 14, 15 and 19, each sent straight to the check.

Stage 4

- [x] 5. `model_client.py`, `run_agent.py` and a scripted model in `tests/`. Proof:
      rules 1, 12, 13, 16 and the scenario of rule 17.
- [x] 6. `openai_model_client.py`. Proof: with the OpenAI SDK given a transport that
      answers from a script in the test, a tool call in a reply becomes a `ToolCall`,
      the second request holds the tool's result against the call's id, and its tool
      choice is none. Rule 21.

Stage 5

- [x] 7. `command_line.py` with the four commands. Proof: through Typer's test runner,
      `reset-store` creates the seed store, `call-tool` as an employee calling
      `approve_expense` prints the refusal and leaves the store unchanged, and `chat`
      with a scripted model prints only the expenses its user can list.
- [ ] 8. The README: how to set it up, how to try it, how to adapt it, the swap points
      and the files, with the architecture diagram in `docs/images/`. Then `chat` by
      hand against a real model as each seed user. It is paid, so it waits on the
      user's word. Proof: on a fresh clone, the README's steps alone give a refused
      call from `call-tool` with no key, and an allowed call from `chat` with one.

## Open questions

- Which model and which server the run by hand in step 8 uses.
- Whether a second request with the tool choice set to none is accepted by the server
  used in step 8. The scripted transport of step 6 cannot show this.

## Notes for the next session

Steps 1 to 7 are done, and step 8's README and diagram are written. On a fresh clone
the README's steps give each refusal from `call-tool` with no key. What is left of
step 8 is `chat` by hand against a real model, which waits on the user's word.
