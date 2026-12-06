"""What an example hands the general part: its tools, its roles and its instructions."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from permissioned_agent.tool_types import Actor, Tool


@dataclass(frozen=True)
class AgentDefinition[ActorT: Actor]:
    """Every tool by name, the tool names each role has, and the model's instructions."""

    tools: Mapping[str, Tool[ActorT, Any]]
    tool_names_for_role: Callable[[str], frozenset[str]]
    instructions_for: Callable[[ActorT], str]
