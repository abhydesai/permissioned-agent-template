"""A ModelClient that calls the Chat Completions API through the OpenAI SDK."""

from collections.abc import Sequence

import openai
from openai.types.chat import (
    ChatCompletionFunctionToolParam,
    ChatCompletionMessage,
    ChatCompletionMessageParam,
    ChatCompletionMessageToolCallUnionParam,
)

from permissioned_agent.model_client import ModelReply, ToolDescription
from permissioned_agent.tool_types import ToolCall

# A function's name holds only letters, digits, "_" and "-", so no tool has this prefix.
CUSTOM_CALL_PREFIX = "custom:"


class OpenAIModelClient:
    """Calls one model on OpenAI's server or another that serves the same API."""

    def __init__(self, client: openai.OpenAI, model: str) -> None:
        self._client = client
        self._model = model

    def first_reply(
        self, instructions: str, message: str, tools: Sequence[ToolDescription]
    ) -> ModelReply:
        """Ask for the reply to the message. The model may return one tool call."""
        response = self._client.chat.completions.create(
            model=self._model,
            messages=_opening_messages(instructions, message),
            # A request with an empty list of tools is rejected, so none are sent then.
            tools=_tool_params(tools) if tools else openai.omit,
            parallel_tool_calls=False if tools else openai.omit,
        )
        reply = response.choices[0].message
        # Every call is kept, a custom call too, so that the run counts them all and
        # runs none when there are several. A custom call's name takes a prefix that no
        # function name can hold, so the check finds no tool and refuses it, even when
        # it is named as a function tool.
        calls = tuple(
            ToolCall(
                id=call.id,
                name=call.function.name,
                arguments_json=call.function.arguments,
            )
            if call.type == "function"
            else ToolCall(
                id=call.id,
                name=CUSTOM_CALL_PREFIX + call.custom.name,
                arguments_json=call.custom.input,
            )
            for call in reply.tool_calls or ()
        )
        return ModelReply(text=_reply_text(reply), tool_calls=calls)

    def answer_after_tool(
        self,
        instructions: str,
        message: str,
        tools: Sequence[ToolDescription],
        call: ToolCall,
        result_text: str,
    ) -> str:
        """Send the tool's result against the call's id and ask for text only."""
        messages: list[ChatCompletionMessageParam] = [
            *_opening_messages(instructions, message),
            {"role": "assistant", "tool_calls": [_call_as_sent(call)]},
            {"role": "tool", "tool_call_id": call.id, "content": result_text},
        ]
        response = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            # The tools are sent again, because the messages hold a call to one of
            # them. The tool choice of none keeps the model from calling another. A
            # role with no tools sends neither, as in the first request.
            tools=_tool_params(tools) if tools else openai.omit,
            tool_choice="none" if tools else openai.omit,
        )
        return _reply_text(response.choices[0].message)


def _call_as_sent(call: ToolCall) -> ChatCompletionMessageToolCallUnionParam:
    """The call in the form the model returned it: a custom call stays a custom call."""
    if call.name.startswith(CUSTOM_CALL_PREFIX):
        return {
            "id": call.id,
            "type": "custom",
            "custom": {
                "name": call.name.removeprefix(CUSTOM_CALL_PREFIX),
                "input": call.arguments_json,
            },
        }
    return {
        "id": call.id,
        "type": "function",
        "function": {"name": call.name, "arguments": call.arguments_json},
    }


def _reply_text(reply: ChatCompletionMessage) -> str:
    # A model that declines puts its explanation in `refusal` and leaves `content` empty.
    return reply.content or reply.refusal or ""


def _opening_messages(
    instructions: str, message: str
) -> list[ChatCompletionMessageParam]:
    return [
        {"role": "system", "content": instructions},
        {"role": "user", "content": message},
    ]


def _tool_params(
    tools: Sequence[ToolDescription],
) -> list[ChatCompletionFunctionToolParam]:
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": dict(tool.arguments_schema),
            },
        }
        for tool in tools
    ]
