# Proposed

A dated list of what has been proposed for this repo and not yet agreed: a feature, a
fix or a change that someone raised and that may or may not be done.

## Keeping this list

- Add an entry when something is proposed and put off, so that it is not forgotten.
- Add new entries at the end.
- When the user agrees to a proposal, create its file in `docs/work/` and delete the
  entry here.
- When the user turns a proposal down, add an entry to `docs/DECISIONS.md` and delete
  the entry here.
- Before proposing something, search this file for an earlier entry on it.

## Entry format

```markdown
### YYYY-MM-DD: what is proposed, in one sentence

- Why: the reason, in a sentence or two.
```

## List

### 2026-12-17: the general package holds the check of whose records a call reaches

- Why: `permissioned_agent` checks only that a tool is among the role's tools. Each tool
  of the example loads the record and calls the policy's rules itself, in a fixed order.
  A person adapting the template writes new tools, and a tool that leaves a step out
  reaches every record with no test failing.
