"""The check: which tools an actor is offered, and whether one tool call may run."""

import json
from typing import Any

from pydantic import ValidationError

from permissioned_agent.agent_definition import AgentDefinition
from permissioned_agent.tool_types import (
    Actor,
    Allowed,
    RefusalReason,
    Refused,
    Tool,
    ToolCall,
    ToolOutcome,
)


def tools_offered_to[ActorT: Actor](
    definition: AgentDefinition[ActorT], actor: ActorT
) -> list[Tool[ActorT, Any]]:
    """The tools of the actor's role, which are the ones the model is shown."""
    allowed_names = definition.tool_names_for_role(actor.role)
    return [tool for name, tool in definition.tools.items() if name in allowed_names]


def check_and_run_tool_call[ActorT: Actor](
    definition: AgentDefinition[ActorT], actor: ActorT, call: ToolCall
) -> ToolOutcome:
    """Run the call when the actor's role has the tool and the arguments fit its type."""
    # The role's tools are read from the definition here, and not taken from what the
    # model was shown, so a call the model was never offered is refused all the same.
    allowed_names = definition.tool_names_for_role(actor.role)
    tool = definition.tools.get(call.name)
    if tool is None or call.name not in allowed_names:
        # One message for a tool outside the role and a name no tool has, so the
        # refusal does not tell which tools other roles have.
        return Refused(
            RefusalReason.TOOL_NOT_ALLOWED, "This tool is not available to this user."
        )
    try:
        # Some model servers send empty text for a tool that takes no arguments.
        parsed = json.loads(call.arguments_json or "{}", parse_float=_whole_as_int)
    except json.JSONDecodeError as error:
        return Refused(RefusalReason.INVALID_ARGUMENTS, f"arguments: {error.msg}")
    try:
        # An extra field is refused here for every tool, whatever its argument type
        # allows, so a field such as a user's id cannot ride along unread. Strict, so
        # that a value of another type, such as true for a number, is not converted.
        arguments = tool.arguments_type.model_validate(
            parsed, strict=True, extra="forbid"
        )
    except ValidationError as error:
        return Refused(RefusalReason.INVALID_ARGUMENTS, _describe(error))
    return tool.run(actor, arguments)


def _whole_as_int(text: str) -> int | float:
    """A JSON number with a fraction part of zero, such as 1.0, as an integer, because
    the schema the model is shown counts it as one."""
    number = float(text)
    return int(number) if number.is_integer() else number


def _describe(error: ValidationError) -> str:
    problems = [
        f"{'.'.join(str(part) for part in problem['loc']) or 'arguments'}: "
        f"{problem['msg']}"
        for problem in error.errors()
    ]
    return "; ".join(problems)


def tool_result_text(outcome: ToolOutcome) -> str:
    """The outcome as the JSON text the model receives, in one shape for both kinds."""
    if isinstance(outcome, Allowed):
        return json.dumps({"outcome": "allowed", "result": outcome.result})
    return json.dumps(
        {"outcome": "refused", "reason": outcome.reason, "message": outcome.message}
    )
