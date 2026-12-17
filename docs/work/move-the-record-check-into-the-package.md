# Move the record check into the general package

Status: planned

## What and why

`permissioned_agent` checks only that a tool is among the role's tools. Each tool of
the example loads the record and calls the policy's rules itself, in a fixed order. A
person adapting the template writes new tools, and a tool that leaves a step out
reaches every record with no test failing.

The user agreed on 2026-12-17 that the general package holds the check of whose
records a call reaches. A tool names how its record is loaded and which rule covers
its action. The package's check loads the record, asks the rules in the fixed order,
and runs the tool only after they pass.

## Spec

- A tool is defined as one of three kinds, and a tool of no kind cannot be defined.

| Kind of tool | What the tool names | What the check does before the tool runs |
|---|---|---|
| On one record, such as `approve_expense` | How the record is loaded from the arguments, the rule for who reaches it, and the rule for the action | Loads the record. Refuses with `record_not_available` when there is none or the actor does not reach it, then with `action_not_allowed` when the action's rule fails. Gives the loaded record to the tool |
| On many records, such as `list_expenses` | How the records are loaded, and the rule for who reaches one | Loads the records and gives the tool only those the actor reaches |
| On no record, such as `submit_expense` | The rule for the action | Refuses with `action_not_allowed` when the rule fails |

- The record steps come after the two checks of today, that the role has the tool and
  that the arguments fit its type, and keep the order the example's tools use now.
- The rules stay plain Python in `expense_example/policy.py`. The general package
  knows no record type and no rule: it calls what the tool names.
- `wrong_state` stays in the tool, since a record's status is not a permission.
- The refusals and their messages stay as they are, so a refusal still does not reveal
  whether a record outside the actor's reach exists.
- The check covers the record it hands to the tool. A tool's own code can still read
  the store, and that stays for the review of a tool to catch.

## Plan

- [ ] 1. `tool_types.py` and `check_and_run_tool_call.py`: the three kinds and the
      record steps, with tools written in the tests. Proof: tests that each kind is
      refused in the order above, that a tool on one record receives the record the
      check loaded, and that a tool on many receives only the records the actor
      reaches.
- [ ] 2. `expense_example/expense_tools.py`: the four tools as the three kinds, with
      the record steps removed from them. Proof: the example's tests of every role
      and tool pass unchanged.
- [ ] 3. `docs/SPEC.md`, `docs/spec/types-functions-and-rules.md` and the README say
      where the record check runs and what a new tool names. An entry in
      `docs/DECISIONS.md` and one in `CHANGELOG.md`. Then this file is deleted with
      its row in the README's file table.

## Open questions

None.

## Notes for the next session

Nothing is built yet. Start at step 1. The exact shape of the three kinds in
`tool_types.py` is settled there.
