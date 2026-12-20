# Decisions

A dated log of decisions about this repo: what was chosen, and what was turned down or not
built.

## Keeping this log

- Add an entry when the user decides for or against something that someone might later
  question or redo, for example a feature that was considered and not built. Leave out
  routine implementation detail.
- Add new entries at the end. Don't edit old entries. To reverse a decision, add a new
  entry that names the one it replaces.
- Before proposing a new approach or feature, search this file for an earlier decision on
  it.
- When this file gets long, move the older entries to `docs/decisions/` and link to them
  from here.

## Entry format

```markdown
### YYYY-MM-DD: the decision in one sentence

- Why: the reason, in a sentence or two.
- Rejected or not built: what was turned down, and why.
```

## Log

### 2026-12-05: the template shows an agent taking on a user's role and permissions

- Why: the owner's words: "the part here we are showing is more just the agent taking
  on roles and getting permissions accordingly. the rest doesnt need to be built".
- Rejected or not built: notifications such as email, a run started by an event with
  no person present, and waiting on a person and resuming.

### 2026-12-05: the example is an expense assistant with three roles and four tools

- Why: it shows both kinds of permission. An employee's agent is never given
  `approve_expense`, and a manager's agent has it and is refused on an expense outside
  the manager's team. Finance can neither submit nor approve, so the roles are not a
  ladder.
- Rejected or not built: customer support with refunds, where the permission is mostly
  a limit on an amount; a shared document workspace, where the tools hardly differ by
  role; `reject_expense` and `export_report`, which repeat what the four tools show.

### 2026-12-05: the permission rules are plain Python in one file

- Why: a service of this size writes its rules in its own code, a reader finds who can
  do what in one file, and it is less code than an engine, which also needs the records
  turned into its own form and the reach for listing written a second time for the
  store.
- Rejected or not built: a policy engine such as Cedar, Open Policy Agent or OpenFGA.
  It attaches behind the functions of `policy.py`.

### 2026-12-05: the first version is tried from a command line

- Why: it is small, and the tests and the README's examples run through the same
  function.
- Rejected or not built: a web page in the first version. It comes in a later stage,
  on the same `run_agent` function.

### 2026-12-05: a run handles one tool call, and no agent loop is built

- Why: the owner's words on a loop with a limit of one call: "forget the loop
  extension".
- Rejected or not built: a loop stopped after one call by a setting, with tests of a
  run of several calls, which one of the four draft specs wrote.

### 2026-12-05: the chat shows only the expenses its user can list

- Why: the chat then never shows a user something outside their reach. A separate
  command, `show-store`, prints every expense for the person running the example, who
  can confirm that a refused call changed nothing.
- Rejected or not built: the whole table printed after each message, which one draft
  spec wrote.

### 2026-12-05: choices made in writing the spec, accepted by the owner when reading it

- Why: the draft specs differed or the question did not come up, and a choice was
  needed to write the spec.
- The store is a SQLite file. The store is not what the template shows, and SQLite
  needs nothing running.
- The model is called through the OpenAI SDK's Chat Completions API. Three of the four
  draft specs used the SDK's Responses API; Chat Completions is what other
  OpenAI-compatible servers serve.
- No agent framework, as all four draft specs chose.
- The model's name comes from the environment and has no default.
- A refusal gives a specific reason, `action_not_allowed` or `wrong_state`, only for a
  record the user can already list. Two draft specs gave one reason for every refusal
  on a record.
- The command `call-tool` sends one tool call to the check with no model.
- A manager reaches direct reports only, one level down.
- Amounts are whole cents, and an expense's id is a whole number.
- Rejected or not built: the Anthropic SDK, which one draft spec used; the status
  rules inside the policy file; a fifth seed user.

### 2026-12-17: the general package checks whose records a call reaches

- Why: each tool of the example loaded its record and asked the policy's rules itself.
  A person adapting the template writes new tools, and a tool that left a step out
  reached every record with no test failing. A tool is now one of three kinds, on one
  record, on many records or on no record, and names how its records are loaded and
  the rules for them. The check asks the rules in a fixed order before the tool runs.
- The rules stay plain Python in the example's policy file, as the 2026-12-05 entry on
  the permission rules says. The refusals and their messages stay as they were.
- Rejected or not built: the status check in the general package, since a record's
  status is not a permission; a check on what a tool's own code reads from the store,
  which is left to the review of a tool.

### 2026-12-20: add the community files from agent-repo-template 2026-12-13

- Why: the repo is public, and GitHub's Community standards checklist looks for a code of
  conduct, a contributing guide, a security policy, issue templates and a pull request
  template. All five were added, as in the other templates of the set; security reports
  go through GitHub's private vulnerability reporting.
- Rejected or not built: an email or forwarding address for reports, since the maintainer
  is one person; the Contributor Covenant, whose promise to investigate every report one
  person cannot keep.
