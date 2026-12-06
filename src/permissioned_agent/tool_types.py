"""The types shared by the check, the run and an example's tools."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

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


@dataclass(frozen=True)
class Tool[ActorT: Actor, ArgumentsT: BaseModel]:
    """A tool the model can call. `run` receives the actor from the program."""

    name: str
    description: str
    arguments_type: type[ArgumentsT]
    run: Callable[[ActorT, ArgumentsT], ToolOutcome]
