"""The record steps of the check, for each of the three kinds of tool, on made-up
letters with no example behind them."""

import json
from dataclasses import dataclass, field

from pydantic import BaseModel

from permissioned_agent.agent_definition import AgentDefinition
from permissioned_agent.check_and_run_tool_call import check_and_run_tool_call
from permissioned_agent.tool_types import (
    Allowed,
    RefusalReason,
    Refused,
    ToolCall,
    ToolOnManyRecords,
    ToolOnNoRecord,
    ToolOnOneRecord,
    ToolOutcome,
)


@dataclass(frozen=True)
class Person:
    id: str
    role: str


@dataclass(frozen=True)
class Letter:
    id: int
    sender_id: str
    reader_id: str


class NoArguments(BaseModel):
    pass


class LetterArguments(BaseModel):
    letter_id: int


def reaches(actor: Person, letter: Letter) -> bool:
    return actor.id in (letter.sender_id, letter.reader_id)


@dataclass
class Letters:
    """A made-up system: a letter is reached by its sender and its reader, burned only
    by its sender, and written by anyone whose role is not guest."""

    letters: dict[int, Letter]
    # Every record a tool received from the check, in order.
    received: list[object] = field(default_factory=list)
    # The steps the check took for `burn_letter`, in order.
    steps: list[str] = field(default_factory=list)

    def load_letter(self, arguments: LetterArguments) -> Letter | None:
        self.steps.append("load")
        return self.letters.get(arguments.letter_id)

    def may_burn(self, actor: Person, letter: Letter) -> bool:
        self.steps.append("action rule")
        return actor.id == letter.sender_id

    def burn_letter(
        self, actor: Person, arguments: LetterArguments, letter: Letter
    ) -> ToolOutcome:
        self.received.append(letter)
        return Allowed({"burned": letter.id})

    def list_letters(
        self, actor: Person, arguments: NoArguments, letters: list[Letter]
    ) -> ToolOutcome:
        self.received.append(letters)
        return Allowed([letter.id for letter in letters])

    def write_letter(self, actor: Person, arguments: NoArguments) -> ToolOutcome:
        self.received.append(None)
        return Allowed("written")

    def definition(self) -> AgentDefinition[Person]:
        return AgentDefinition(
            tools={
                "burn_letter": ToolOnOneRecord(
                    name="burn_letter",
                    description="Burn a letter.",
                    arguments_type=LetterArguments,
                    load_record=self.load_letter,
                    reaches=reaches,
                    may_act=self.may_burn,
                    record_not_available_message="No such letter for this person.",
                    action_not_allowed_message=lambda arguments: (
                        f"This person may not burn letter {arguments.letter_id}."
                    ),
                    run=self.burn_letter,
                ),
                "list_letters": ToolOnManyRecords(
                    name="list_letters",
                    description="List letters.",
                    arguments_type=NoArguments,
                    load_records=lambda actor, arguments: self.letters.values(),
                    reaches=reaches,
                    run=self.list_letters,
                ),
                "write_letter": ToolOnNoRecord(
                    name="write_letter",
                    description="Write a letter.",
                    arguments_type=NoArguments,
                    may_act=lambda actor: actor.role != "guest",
                    action_not_allowed_message="A guest may not write a letter.",
                    run=self.write_letter,
                ),
            },
            tool_names_for_role=lambda role: frozenset(
                {"burn_letter", "list_letters", "write_letter"}
            ),
            instructions_for=lambda actor: "",
        )


ANA = Person("ana", "member")
BEN = Person("ben", "member")
GUS = Person("gus", "guest")
ANA_TO_BEN = Letter(1, sender_id="ana", reader_id="ben")
BEN_TO_ANA = Letter(2, sender_id="ben", reader_id="ana")
BEN_TO_GUS = Letter(3, sender_id="ben", reader_id="gus")
NO_SUCH_LETTER = 99


def letters() -> Letters:
    return Letters({letter.id: letter for letter in (ANA_TO_BEN, BEN_TO_ANA, BEN_TO_GUS)})


def call(
    system: Letters, actor: Person, name: str, /, **arguments: object
) -> ToolOutcome:
    tool_call = ToolCall(id="call_1", name=name, arguments_json=json.dumps(arguments))
    return check_and_run_tool_call(system.definition(), actor, tool_call)


def test_a_tool_on_one_record_receives_the_record_the_check_loaded() -> None:
    system = letters()

    outcome = call(system, ANA, "burn_letter", letter_id=1)

    assert outcome == Allowed({"burned": 1})
    assert system.received == [ANA_TO_BEN]


def test_a_record_outside_the_actors_reach_is_refused_as_one_that_does_not_exist() -> (
    None
):
    system = letters()

    outside_reach = call(system, ANA, "burn_letter", letter_id=3)
    no_such_record = call(system, ANA, "burn_letter", letter_id=NO_SUCH_LETTER)

    assert outside_reach == no_such_record
    assert outside_reach == Refused(
        RefusalReason.RECORD_NOT_AVAILABLE, "No such letter for this person."
    )
    assert system.received == []


def test_a_reached_record_the_actor_may_not_act_on_is_refused_before_the_tool_runs() -> (
    None
):
    system = letters()

    outcome = call(system, ANA, "burn_letter", letter_id=2)

    assert outcome == Refused(
        RefusalReason.ACTION_NOT_ALLOWED, "This person may not burn letter 2."
    )
    assert system.received == []


def test_a_record_that_fails_both_rules_gets_the_refusal_for_reach() -> None:
    # Ana neither reaches letter 3 nor may burn it. The refusal is the one for reach,
    # and the action's rule is not asked.
    system = letters()

    outcome = call(system, ANA, "burn_letter", letter_id=3)

    assert isinstance(outcome, Refused)
    assert outcome.reason is RefusalReason.RECORD_NOT_AVAILABLE
    assert system.steps == ["load"]


def test_the_arguments_are_checked_before_any_record_is_loaded() -> None:
    system = letters()

    outcome = call(system, ANA, "burn_letter", letter_id="1")

    assert isinstance(outcome, Refused)
    assert outcome.reason is RefusalReason.INVALID_ARGUMENTS
    assert system.steps == []


def test_a_tool_on_many_records_receives_only_the_records_the_actor_reaches() -> None:
    system = letters()

    outcome = call(system, ANA, "list_letters")

    assert outcome == Allowed([1, 2])
    assert system.received == [[ANA_TO_BEN, BEN_TO_ANA]]


def test_a_tool_on_many_records_runs_with_no_records_when_the_actor_reaches_none() -> (
    None
):
    outcome = call(letters(), Person("zed", "member"), "list_letters")

    assert outcome == Allowed([])


def test_a_tool_on_no_record_is_refused_when_its_rule_fails_and_does_not_run() -> None:
    system = letters()

    outcome = call(system, GUS, "write_letter")

    assert outcome == Refused(
        RefusalReason.ACTION_NOT_ALLOWED, "A guest may not write a letter."
    )
    assert system.received == []


def test_a_tool_on_no_record_runs_when_its_rule_passes() -> None:
    assert call(letters(), ANA, "write_letter") == Allowed("written")
