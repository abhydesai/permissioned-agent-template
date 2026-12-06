"""One run: one message from one user, at most one tool call, one answer."""

from dataclasses import dataclass

from permissioned_agent.agent_definition import AgentDefinition
from permissioned_agent.check_and_run_tool_call import (
    check_and_run_tool_call,
    tool_result_text,
    tools_offered_to,
)
from permissioned_agent.model_client import ModelClient, ToolDescription
from permissioned_agent.tool_types import Actor, ToolCall, ToolOutcome

SEVERAL_TOOL_CALLS_ANSWER = (
    "The model asked for more than one tool call. A run handles one, so none was run."
)


@dataclass(frozen=True)
class ToolCallRecord:
    """A tool call the model returned and what the check and the tool made of it."""

    call: ToolCall
    outcome: ToolOutcome


@dataclass(frozen=True)
class RunResult:
    """What a run did: the tools the model was shown, the call if any, the answer."""

    offered_tool_names: tuple[str, ...]
    tool_calls: tuple[ToolCallRecord, ...]
    answer: str


def run_agent[ActorT: Actor](
    definition: AgentDefinition[ActorT],
    model: ModelClient,
    actor: ActorT,
    message: str,
) -> RunResult:
    """Answer one message for the actor. The actor comes from the caller, never from
    the message or the model."""
    offered = tools_offered_to(definition, actor)
    offered_names = tuple(tool.name for tool in offered)
    descriptions = [
        ToolDescription(
            tool.name, tool.description, tool.arguments_type.model_json_schema()
        )
        for tool in offered
    ]
    instructions = definition.instructions_for(actor)

    reply = model.first_reply(instructions, message, descriptions)
    if not reply.tool_calls:
        return RunResult(offered_names, (), reply.text)
    if len(reply.tool_calls) > 1:
        # The reply's text is not used, because it may speak of calls that did not run.
        return RunResult(offered_names, (), SEVERAL_TOOL_CALLS_ANSWER)

    call = reply.tool_calls[0]
    # A refusal is a result like any other, so the model can tell the user about it.
    outcome = check_and_run_tool_call(definition, actor, call)
    answer = model.answer_after_tool(
        instructions, message, descriptions, call, tool_result_text(outcome)
    )
    return RunResult(offered_names, (ToolCallRecord(call, outcome),), answer)
