"""The types shared by the check, the run and an example's tools."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, JsonValue


class Actor(Protocol):
    """The user the agent acts for. The general part knows only its id and role."""

    # Read-only properties, so that a frozen dataclass whose role is an enum of strings
    # is an Actor.
    @property
    def id(self) -> str: ...

    @property
    def role(self) -> str: ...


@dataclass(frozen=True)
class ToolCall:
    """One tool call as the model returned it, with its arguments still as JSON text."""

    id: str
    name: str
    arguments_json: str


class RefusalReason(StrEnum):
    TOOL_NOT_ALLOWED = "tool_not_allowed"
    INVALID_ARGUMENTS = "invalid_arguments"
    RECORD_NOT_AVAILABLE = "record_not_available"
    ACTION_NOT_ALLOWED = "action_not_allowed"
    WRONG_STATE = "wrong_state"


@dataclass(frozen=True)
class Allowed:
    """The tool ran, and this is what it returned."""

    result: JsonValue


@dataclass(frozen=True)
class Refused:
    """The call was not carried out. A refusal is a tool result, not an error."""

    reason: RefusalReason
    message: str


ToolOutcome = Allowed | Refused


# A tool is one of the three kinds below. Each names the rules for whose records it
# reaches, and the check asks them before the tool runs. The check covers the record
# it hands to the tool: a tool's own code can still read the store, which is left to
# the review of a tool.


@dataclass(frozen=True)
class ToolOnOneRecord[ActorT: Actor, ArgumentsT: BaseModel, RecordT]:
    """A tool that acts on one record. `run` receives the record the check loaded."""

    name: str
    description: str
    arguments_type: type[ArgumentsT]
    # Returns None when there is no such record.
    load_record: Callable[[ArgumentsT], RecordT | None]
    reaches: Callable[[ActorT, RecordT], bool]
    may_act: Callable[[ActorT, RecordT], bool]
    # One message for no record and a record outside the actor's reach, so the refusal
    # does not reveal whether such a record exists.
    record_not_available_message: str
    action_not_allowed_message: Callable[[ArgumentsT], str]
    run: Callable[[ActorT, ArgumentsT, RecordT], ToolOutcome]


@dataclass(frozen=True)
class ToolOnManyRecords[ActorT: Actor, ArgumentsT: BaseModel, RecordT]:
    """A tool that reads many records. `run` receives only those the actor reaches."""

    name: str
    description: str
    arguments_type: type[ArgumentsT]
    # Receives the actor, so that a store can return only that actor's records. The
    # check asks `reaches` for each record all the same.
    load_records: Callable[[ActorT, ArgumentsT], Iterable[RecordT]]
    reaches: Callable[[ActorT, RecordT], bool]
    run: Callable[[ActorT, ArgumentsT, list[RecordT]], ToolOutcome]


@dataclass(frozen=True)
class ToolOnNoRecord[ActorT: Actor, ArgumentsT: BaseModel]:
    """A tool that acts on no existing record, such as one that creates a record."""

    name: str
    description: str
    arguments_type: type[ArgumentsT]
    may_act: Callable[[ActorT], bool]
    action_not_allowed_message: str
    run: Callable[[ActorT, ArgumentsT], ToolOutcome]


# A tool the model can call. Every kind's `run` receives the actor from the program.
type Tool[ActorT: Actor, ArgumentsT: BaseModel] = (
    ToolOnOneRecord[ActorT, ArgumentsT, Any]
    | ToolOnManyRecords[ActorT, ArgumentsT, Any]
    | ToolOnNoRecord[ActorT, ArgumentsT]
)
