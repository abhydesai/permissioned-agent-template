"""The interface to a model, and the types of what goes to it and comes back."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from permissioned_agent.tool_types import ToolCall


@dataclass(frozen=True)
class ToolDescription:
    """A tool as the model is shown it."""

    name: str
    description: str
    arguments_schema: Mapping[str, object]


@dataclass(frozen=True)
class ModelReply:
    """The model's first reply: text, tool calls, or both."""

    text: str
    tool_calls: tuple[ToolCall, ...]


class ModelClient(Protocol):
    """The two requests a run makes."""

    def first_reply(
        self, instructions: str, message: str, tools: Sequence[ToolDescription]
    ) -> ModelReply:
        """Send the instructions, the message and the tools the model may call."""
        ...

    def answer_after_tool(
        self,
        instructions: str,
        message: str,
        tools: Sequence[ToolDescription],
        call: ToolCall,
        result_text: str,
    ) -> str:
        """Send the tool call's result and get the answer in text, with no further
        tool call."""
        ...
