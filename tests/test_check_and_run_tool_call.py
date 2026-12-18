"""The check, on a made-up definition of two roles with no example behind it."""

import datetime
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from pydantic import BaseModel

from permissioned_agent.agent_definition import AgentDefinition
from permissioned_agent.check_and_run_tool_call import (
    check_and_run_tool_call,
    tool_result_text,
    tools_offered_to,
)
from permissioned_agent.tool_types import (
    Allowed,
    RefusalReason,
    Refused,
    ToolCall,
    ToolOnNoRecord,
    ToolOutcome,
)


@dataclass(frozen=True)
class Person:
    id: str
    role: str


def open_tool[ArgumentsT: BaseModel](
    name: str,
    arguments_type: type[ArgumentsT],
    run: Callable[[Person, ArgumentsT], ToolOutcome],
) -> ToolOnNoRecord[Person, ArgumentsT]:
    """A tool on no record whose rule lets every actor act. The record steps have
    their own tests, in test_record_check.py."""
    return ToolOnNoRecord(name, name, arguments_type, lambda actor: True, "", run)


class NoArguments(BaseModel):
    pass


# Neither type forbids extra fields itself. The check does.
class NoteArguments(BaseModel):
    text: str


@dataclass
class Notebook:
    """A made-up system with a tool for readers and writers and one for writers only."""

    notes: list[str] = field(default_factory=list)

    def read_notes(self, actor: Person, arguments: NoArguments) -> ToolOutcome:
        return Allowed(list(self.notes))

    def add_note(self, actor: Person, arguments: NoteArguments) -> ToolOutcome:
        if not arguments.text:
            return Refused(RefusalReason.WRONG_STATE, "An empty note is not kept.")
        self.notes.append(f"{actor.id}: {arguments.text}")
        return Allowed({"count": len(self.notes)})

    def definition(self) -> AgentDefinition[Person]:
        role_tools = {
            "reader": frozenset({"read_notes"}),
            "writer": frozenset({"read_notes", "add_note"}),
        }
        return AgentDefinition(
            tools={
                "read_notes": open_tool("read_notes", NoArguments, self.read_notes),
                "add_note": open_tool("add_note", NoteArguments, self.add_note),
            },
            tool_names_for_role=lambda role: role_tools.get(role, frozenset()),
            instructions_for=lambda actor: f"You act for {actor.id}.",
        )


READER = Person("rita", "reader")
WRITER = Person("walt", "writer")


def call(name: str, arguments: dict[str, object] | None = None) -> ToolCall:
    return ToolCall(id="call_1", name=name, arguments_json=json.dumps(arguments or {}))


def test_an_actor_is_offered_exactly_the_tools_of_their_role() -> None:
    definition = Notebook().definition()

    assert [tool.name for tool in tools_offered_to(definition, READER)] == ["read_notes"]
    assert {tool.name for tool in tools_offered_to(definition, WRITER)} == {
        "read_notes",
        "add_note",
    }
    assert tools_offered_to(definition, Person("x", "unknown role")) == []


def test_a_call_to_a_tool_of_the_role_runs_with_the_programs_actor() -> None:
    notebook = Notebook()

    outcome = check_and_run_tool_call(
        notebook.definition(), WRITER, call("add_note", {"text": "hello"})
    )

    assert outcome == Allowed({"count": 1})
    assert notebook.notes == ["walt: hello"]


def test_a_call_to_a_tool_outside_the_role_is_refused_and_does_not_run() -> None:
    notebook = Notebook()

    outcome = check_and_run_tool_call(
        notebook.definition(), READER, call("add_note", {"text": "hello"})
    )

    assert isinstance(outcome, Refused)
    assert outcome.reason is RefusalReason.TOOL_NOT_ALLOWED
    assert notebook.notes == []


def test_a_tool_removed_from_the_role_after_it_was_offered_is_refused() -> None:
    notebook = Notebook()
    role_tools = {"writer": frozenset({"add_note"})}
    definition = AgentDefinition[Person](
        tools=notebook.definition().tools,
        tool_names_for_role=lambda role: role_tools[role],
        instructions_for=lambda actor: "",
    )
    assert [tool.name for tool in tools_offered_to(definition, WRITER)] == ["add_note"]
    role_tools["writer"] = frozenset()

    outcome = check_and_run_tool_call(definition, WRITER, call("add_note", {"text": "x"}))

    assert isinstance(outcome, Refused)
    assert outcome.reason is RefusalReason.TOOL_NOT_ALLOWED
    assert notebook.notes == []


def test_a_name_no_tool_has_gives_the_same_outcome_as_a_tool_outside_the_role() -> None:
    definition = Notebook().definition()

    outside_the_role = check_and_run_tool_call(definition, READER, call("add_note"))
    no_such_tool = check_and_run_tool_call(definition, READER, call("delete_notes"))

    assert no_such_tool == outside_the_role


@pytest.mark.parametrize(
    "arguments_json",
    [
        '{"text": "hello", "user_id": "rita"}',
        '{"text": 5}',
        "{}",
        "not json",
    ],
)
def test_arguments_that_do_not_fit_the_tools_type_are_refused_and_the_tool_does_not_run(
    arguments_json: str,
) -> None:
    notebook = Notebook()

    outcome = check_and_run_tool_call(
        notebook.definition(), WRITER, ToolCall("call_1", "add_note", arguments_json)
    )

    assert isinstance(outcome, Refused)
    assert outcome.reason is RefusalReason.INVALID_ARGUMENTS
    assert notebook.notes == []


class CountArguments(BaseModel):
    count: int


def count_definition() -> AgentDefinition[Person]:
    def count(actor: Person, arguments: CountArguments) -> ToolOutcome:
        return Allowed(arguments.count)

    return AgentDefinition(
        tools={"count": open_tool("count", CountArguments, count)},
        tool_names_for_role=lambda role: frozenset({"count"}),
        instructions_for=lambda actor: "",
    )


@pytest.mark.parametrize(
    ("value", "number"),
    [
        ("3", 3),
        ("3.0", 3),
        ("-9223372036854775808.0", -(2**63)),
        ("1e999", 10**999),
    ],
)
def test_a_whole_number_is_accepted_for_a_whole_number_argument_as_its_schema_says(
    value: str, number: int
) -> None:
    outcome = check_and_run_tool_call(
        count_definition(), READER, ToolCall("call_1", "count", f'{{"count": {value}}}')
    )

    assert outcome == Allowed(number)


@pytest.mark.parametrize(
    "value", ["1" * 4301, "1e4300", "1.5e999999999", "1e9999999999999999999"]
)
def test_a_number_longer_than_python_reads_from_json_is_refused_and_raises_nothing(
    value: str,
) -> None:
    outcome = check_and_run_tool_call(
        count_definition(), READER, ToolCall("call_1", "count", f'{{"count": {value}}}')
    )

    assert outcome == Refused(
        RefusalReason.INVALID_ARGUMENTS, "arguments: a number is too long"
    )


@pytest.mark.parametrize("value", ["3.5", "true", '"3"', "3.0000000000000001"])
def test_a_value_that_is_not_a_whole_number_is_refused_for_a_whole_number_argument(
    value: str,
) -> None:
    outcome = check_and_run_tool_call(
        count_definition(), READER, ToolCall("call_1", "count", f'{{"count": {value}}}')
    )

    assert isinstance(outcome, Refused)
    assert outcome.reason is RefusalReason.INVALID_ARGUMENTS


class DayArguments(BaseModel):
    day: datetime.date


def test_a_value_the_schema_shows_as_a_string_such_as_a_date_is_accepted() -> None:
    def plan(actor: Person, arguments: DayArguments) -> ToolOutcome:
        return Allowed(arguments.day.isoformat())

    definition = AgentDefinition[Person](
        tools={"plan": open_tool("plan", DayArguments, plan)},
        tool_names_for_role=lambda role: frozenset({"plan"}),
        instructions_for=lambda actor: "",
    )

    outcome = check_and_run_tool_call(
        definition, READER, ToolCall("call_1", "plan", '{"day": "2026-12-05"}')
    )

    assert outcome == Allowed("2026-12-05")


def test_empty_arguments_text_is_read_as_no_arguments() -> None:
    notebook = Notebook(notes=["a note"])

    outcome = check_and_run_tool_call(
        notebook.definition(), READER, ToolCall("call_1", "read_notes", "")
    )

    assert outcome == Allowed(["a note"])


def test_a_refusal_from_the_tool_is_returned_and_raises_nothing() -> None:
    outcome = check_and_run_tool_call(
        Notebook().definition(), WRITER, call("add_note", {"text": ""})
    )

    assert outcome == Refused(RefusalReason.WRONG_STATE, "An empty note is not kept.")


def test_an_error_that_is_not_a_refusal_is_raised() -> None:
    def fail(actor: Person, arguments: NoArguments) -> ToolOutcome:
        raise OSError("the store failed")

    definition = AgentDefinition[Person](
        tools={"read_notes": open_tool("read_notes", NoArguments, fail)},
        tool_names_for_role=lambda role: frozenset({"read_notes"}),
        instructions_for=lambda actor: "",
    )

    with pytest.raises(OSError, match="the store failed"):
        check_and_run_tool_call(definition, READER, call("read_notes"))


def test_the_model_receives_a_refusal_in_the_same_shape_as_a_success() -> None:
    allowed = json.loads(tool_result_text(Allowed({"count": 1})))
    refused = json.loads(
        tool_result_text(Refused(RefusalReason.TOOL_NOT_ALLOWED, "Not available."))
    )

    assert allowed == {"outcome": "allowed", "result": {"count": 1}}
    assert refused == {
        "outcome": "refused",
        "reason": "tool_not_allowed",
        "message": "Not available.",
    }


def test_the_general_part_holds_no_name_from_the_expense_example() -> None:
    package = Path(__file__).parent.parent / "src" / "permissioned_agent"
    names_of_the_example = ("expens", "reimburs", "manager", "finance")

    files_with_a_name = [
        path.name
        for path in package.rglob("*.py")
        if any(name in path.read_text().lower() for name in names_of_the_example)
    ]

    assert files_with_a_name == []
