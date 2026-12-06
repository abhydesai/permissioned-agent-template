"""The OpenAI model client, with the SDK given a transport that answers from a script,
so that no request leaves the test."""

import json
import socket
from pathlib import Path
from typing import Any

import httpx2
import openai
import pytest
from pytest_socket import SocketBlockedError

from expense_example.define_expense_agent import build_agent_definition
from expense_example.expense_store import ExpenseStore
from expense_example.records import Status
from permissioned_agent.model_client import ToolDescription
from permissioned_agent.openai_model_client import OpenAIModelClient
from permissioned_agent.run_agent import run_agent
from permissioned_agent.tool_types import RefusalReason, Refused, ToolCall

TOOLS = [
    ToolDescription(
        "add_note",
        "Add a note.",
        {"type": "object", "properties": {"text": {"type": "string"}}},
    )
]


def completion(message: dict[str, Any]) -> dict[str, Any]:
    """A Chat Completions response holding this assistant message."""
    return {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 0,
        "model": "a-model",
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", **message},
            }
        ],
    }


def client_answering(
    message: dict[str, Any], sent: list[dict[str, Any]]
) -> OpenAIModelClient:
    """A client whose server answers every request with this message and keeps each
    request's body in `sent`."""

    def answer(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json=completion(message))

    sdk = openai.OpenAI(
        api_key="a-made-up-key",
        base_url="http://model.test/v1",
        http_client=httpx2.Client(transport=httpx2.MockTransport(answer)),
        max_retries=0,
    )
    return OpenAIModelClient(sdk, "a-model")


def test_a_tool_call_in_a_reply_becomes_a_tool_call_of_the_run() -> None:
    sent: list[dict[str, Any]] = []
    tool_call = {
        "id": "call_abc",
        "type": "function",
        "function": {"name": "add_note", "arguments": '{"text": "hello"}'},
    }
    client = client_answering({"content": None, "tool_calls": [tool_call]}, sent)

    reply = client.first_reply("Be brief.", "note hello", TOOLS)

    assert reply.tool_calls == (ToolCall("call_abc", "add_note", '{"text": "hello"}'),)
    assert reply.text == ""


def test_a_custom_call_is_kept_so_that_a_reply_with_two_calls_runs_neither() -> None:
    sent: list[dict[str, Any]] = []
    tool_calls = [
        {
            "id": "call_1",
            "type": "function",
            "function": {"name": "add_note", "arguments": '{"text": "hello"}'},
        },
        {"id": "call_2", "type": "custom", "custom": {"name": "shell", "input": "ls"}},
    ]
    client = client_answering({"content": None, "tool_calls": tool_calls}, sent)

    reply = client.first_reply("Be brief.", "note hello", TOOLS)

    assert [call.name for call in reply.tool_calls] == ["add_note", "custom:shell"]


def test_a_lone_custom_call_named_as_a_tool_of_the_role_is_refused_and_runs_nothing(
    tmp_path: Path,
) -> None:
    store = ExpenseStore(tmp_path / "store.sqlite3")
    store.reset_with_seed_data()
    dev = store.get_user("dev")
    assert dev is not None
    custom_call = {
        "id": "call_1",
        "type": "custom",
        "custom": {"name": "approve_expense", "input": '{"expense_id": 1}'},
    }
    client = client_answering({"content": None, "tool_calls": [custom_call]}, [])

    result = run_agent(build_agent_definition(store), client, dev, "approve 1")

    [record] = result.tool_calls
    assert isinstance(record.outcome, Refused)
    assert record.outcome.reason is RefusalReason.TOOL_NOT_ALLOWED
    expense = store.get_expense(1)
    assert expense is not None and expense.status is Status.SUBMITTED


def test_the_second_request_sends_a_custom_call_back_as_a_custom_call() -> None:
    sent: list[dict[str, Any]] = []
    client = client_answering({"content": "That tool is not available."}, sent)
    call = ToolCall("call_1", "custom:shell", "ls")

    client.answer_after_tool("Be brief.", "list files", TOOLS, call, "{}")

    assert sent[0]["messages"][2]["tool_calls"] == [
        {"id": "call_1", "type": "custom", "custom": {"name": "shell", "input": "ls"}}
    ]


def test_a_refusal_from_the_model_is_returned_as_its_answer() -> None:
    sent: list[dict[str, Any]] = []
    client = client_answering({"content": None, "refusal": "I cannot help."}, sent)
    call = ToolCall("call_abc", "add_note", "{}")

    reply = client.first_reply("Be brief.", "hello", TOOLS)
    answer = client.answer_after_tool("Be brief.", "note", TOOLS, call, "{}")

    assert (reply.text, answer) == ("I cannot help.", "I cannot help.")


def test_the_first_request_holds_the_tools_and_turns_parallel_tool_calls_off() -> None:
    sent: list[dict[str, Any]] = []
    client = client_answering({"content": "Hello."}, sent)

    reply = client.first_reply("Be brief.", "hello", TOOLS)

    assert (reply.text, reply.tool_calls) == ("Hello.", ())
    request = sent[0]
    assert request["model"] == "a-model"
    assert request["messages"] == [
        {"role": "system", "content": "Be brief."},
        {"role": "user", "content": "hello"},
    ]
    assert [tool["function"]["name"] for tool in request["tools"]] == ["add_note"]
    assert request["tools"][0]["function"]["parameters"] == TOOLS[0].arguments_schema
    assert request["parallel_tool_calls"] is False


def test_a_first_request_with_no_tools_sends_no_tool_fields() -> None:
    sent: list[dict[str, Any]] = []
    client = client_answering({"content": "Hello."}, sent)

    client.first_reply("Be brief.", "hello", [])

    assert "tools" not in sent[0] and "parallel_tool_calls" not in sent[0]


def test_a_second_request_for_a_role_with_no_tools_sends_no_tool_fields() -> None:
    sent: list[dict[str, Any]] = []
    client = client_answering({"content": "That was refused."}, sent)
    call = ToolCall("call_abc", "add_note", "{}")

    client.answer_after_tool("Be brief.", "note", [], call, '{"outcome": "refused"}')

    assert "tools" not in sent[0] and "tool_choice" not in sent[0]
    assert sent[0]["messages"][3]["tool_call_id"] == "call_abc"


def test_the_second_request_holds_the_result_and_the_tool_choice_none() -> None:
    sent: list[dict[str, Any]] = []
    client = client_answering({"content": "The note is added."}, sent)
    call = ToolCall("call_abc", "add_note", '{"text": "hello"}')

    answer = client.answer_after_tool(
        "Be brief.", "note hello", TOOLS, call, '{"outcome": "allowed", "result": 1}'
    )

    assert answer == "The note is added."
    request = sent[0]
    assert request["tool_choice"] == "none"
    assert request["messages"][2]["tool_calls"] == [
        {
            "id": "call_abc",
            "type": "function",
            "function": {"name": "add_note", "arguments": '{"text": "hello"}'},
        }
    ]
    assert request["messages"][3] == {
        "role": "tool",
        "tool_call_id": "call_abc",
        "content": '{"outcome": "allowed", "result": 1}',
    }


@pytest.mark.filterwarnings("ignore:A test tried to use socket")
def test_the_tests_run_with_network_access_turned_off() -> None:
    with pytest.raises(SocketBlockedError):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
