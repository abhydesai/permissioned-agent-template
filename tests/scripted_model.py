"""A made-up model for the tests: it returns what the test scripted and keeps what it
was sent."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from permissioned_agent.model_client import ModelReply, ToolDescription
from permissioned_agent.tool_types import ToolCall


@dataclass
class ScriptedModel:
    """Returns `reply` first, and `answer` after a tool call."""

    reply: ModelReply
    answer: str = "Done."
    requests: int = 0
    tools_shown: list[str] = field(default_factory=list)
    instructions_seen: str = ""
    result_texts: list[str] = field(default_factory=list)

    def first_reply(
        self, instructions: str, message: str, tools: Sequence[ToolDescription]
    ) -> ModelReply:
        self.requests += 1
        self.instructions_seen = instructions
        self.tools_shown = [tool.name for tool in tools]
        return self.reply

    def answer_after_tool(
        self,
        instructions: str,
        message: str,
        tools: Sequence[ToolDescription],
        call: ToolCall,
        result_text: str,
    ) -> str:
        self.requests += 1
        self.result_texts.append(result_text)
        return self.answer


def calls(*tool_calls: tuple[str, str]) -> ModelReply:
    """A reply holding these tool calls, each a tool's name and its arguments' JSON."""
    return ModelReply(
        text="",
        tool_calls=tuple(
            ToolCall(id=f"call_{number}", name=name, arguments_json=arguments_json)
            for number, (name, arguments_json) in enumerate(tool_calls, start=1)
        ),
    )
