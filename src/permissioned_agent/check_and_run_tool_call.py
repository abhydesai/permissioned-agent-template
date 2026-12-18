"""The check: which tools an actor is offered, and whether one tool call may run."""

import json
from decimal import Decimal, InvalidOperation
from typing import Any, assert_never

from pydantic import ValidationError

from permissioned_agent.agent_definition import AgentDefinition
from permissioned_agent.tool_types import (
    Actor,
    Allowed,
    RefusalReason,
    Refused,
    Tool,
    ToolCall,
    ToolOnManyRecords,
    ToolOnNoRecord,
    ToolOnOneRecord,
    ToolOutcome,
)

# Python reads a JSON integer of at most this many digits, and raises on a longer one.
_MOST_INTEGER_DIGITS = 4300


def tools_offered_to[ActorT: Actor](
    definition: AgentDefinition[ActorT], actor: ActorT
) -> list[Tool[ActorT, Any]]:
    """The tools of the actor's role, which are the ones the model is shown."""
    allowed_names = definition.tool_names_for_role(actor.role)
    return [tool for name, tool in definition.tools.items() if name in allowed_names]


def check_and_run_tool_call[ActorT: Actor](
    definition: AgentDefinition[ActorT], actor: ActorT, call: ToolCall
) -> ToolOutcome:
    """Run the call when the actor's role has the tool, the arguments fit its type and
    the tool's rules let the actor reach the record and take the action."""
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
    except ValueError:
        # Raised for an integer longer than Python reads from JSON.
        return Refused(RefusalReason.INVALID_ARGUMENTS, "arguments: a number is too long")
    try:
        # An extra field is refused here for every tool, whatever its argument type
        # allows, so a field such as a user's id cannot ride along unread. Strict, so
        # that a value of another type, such as true for a number, is not converted.
        # Validated as JSON, so that a value the schema shows as a string, such as a
        # date, is read as JSON gives it.
        arguments = tool.arguments_type.model_validate_json(
            json.dumps(parsed), strict=True, extra="forbid"
        )
    except ValidationError as error:
        return Refused(RefusalReason.INVALID_ARGUMENTS, _describe(error))
    return _check_records_and_run(tool, actor, arguments)


def _check_records_and_run[ActorT: Actor](
    tool: Tool[ActorT, Any], actor: ActorT, arguments: Any
) -> ToolOutcome:
    """Ask the rules the tool names, in a fixed order, and run it when they pass."""
    if isinstance(tool, ToolOnOneRecord):
        record = tool.load_record(arguments)
        # Reach is asked before the action, so a record outside the actor's reach gets
        # the refusal of a record that does not exist, whatever the action's rule says.
        if record is None or not tool.reaches(actor, record):
            return Refused(
                RefusalReason.RECORD_NOT_AVAILABLE, tool.record_not_available_message
            )
        if not tool.may_act(actor, record):
            return Refused(
                RefusalReason.ACTION_NOT_ALLOWED,
                tool.action_not_allowed_message(arguments),
            )
        return tool.run(actor, arguments, record)
    if isinstance(tool, ToolOnManyRecords):
        reached = [
            record
            for record in tool.load_records(actor, arguments)
            if tool.reaches(actor, record)
        ]
        return tool.run(actor, arguments, reached)
    if isinstance(tool, ToolOnNoRecord):
        if not tool.may_act(actor):
            return Refused(
                RefusalReason.ACTION_NOT_ALLOWED, tool.action_not_allowed_message
            )
        return tool.run(actor, arguments)
    # Raises for an object of none of the three kinds, which only code that skips the
    # type check can put in a definition.
    assert_never(tool)


def _whole_as_int(text: str) -> int | float:
    """A JSON number with a fraction part of zero, such as 1.0, as an integer, because
    the schema the model is shown counts it as one."""
    # Decided on the number as written, because a float would round
    # 12.0000000000000001 to 12. The digits are bounded as for a JSON integer, so that
    # 1.0 and 1 give the same outcome, and a short text such as 1e999999999 does not
    # become an integer of a billion digits. Its size is the argument type's to bound.
    try:
        number = Decimal(text)
    except InvalidOperation:
        # Raised for an exponent past what Decimal holds, such as 1e9999999999999999999.
        raise ValueError("a number is too long") from None
    if number.adjusted() >= _MOST_INTEGER_DIGITS:
        raise ValueError("a number is too long")
    if number == number.to_integral_value():
        return int(number)
    return float(text)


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
