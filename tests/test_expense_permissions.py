"""The permissions of the expense example: each call is sent straight to the check, on
the seed data in a temporary folder, with no model."""

import json
from pathlib import Path
from typing import Any

import pytest

from expense_example import policy
from expense_example.define_expense_agent import build_agent_definition
from expense_example.expense_store import ExpenseStore
from expense_example.expense_tools import build_tools
from expense_example.records import Expense, Role, Status, User
from permissioned_agent.agent_definition import AgentDefinition
from permissioned_agent.check_and_run_tool_call import check_and_run_tool_call
from permissioned_agent.tool_types import (
    Allowed,
    RefusalReason,
    Refused,
    ToolCall,
    ToolOutcome,
)

# In the seed data Maria reports to Dev and Sam reports to nobody. Expenses 1 and 2 are
# Maria's and submitted, 3 is Sam's and submitted, 4 is Dev's own and submitted, 5 is
# Maria's and approved, 6 is Sam's and reimbursed.
NO_SUCH_EXPENSE = 999


@pytest.fixture
def store(tmp_path: Path) -> ExpenseStore:
    store = ExpenseStore(tmp_path / "store.sqlite3")
    store.reset_with_seed_data()
    return store


def call_tool(
    store: ExpenseStore, user_id: str, tool: str, /, **arguments: object
) -> ToolOutcome:
    user = store.get_user(user_id)
    assert user is not None
    call = ToolCall(id="call_1", name=tool, arguments_json=json.dumps(arguments))
    return check_and_run_tool_call(build_agent_definition(store), user, call)


def result_of(outcome: ToolOutcome) -> Any:
    assert isinstance(outcome, Allowed)
    return outcome.result


def reason_of(outcome: ToolOutcome) -> RefusalReason:
    assert isinstance(outcome, Refused)
    return outcome.reason


def status_of(store: ExpenseStore, expense_id: int) -> Status:
    expense = store.get_expense(expense_id)
    assert expense is not None
    return expense.status


@pytest.mark.parametrize(
    ("user_id", "listed_ids"),
    [
        ("maria", [1, 2, 5]),
        ("sam", [3, 6]),
        ("dev", [1, 2, 4, 5]),
        ("fay", [1, 2, 3, 4, 5, 6]),
    ],
)
def test_listing_returns_own_expenses_a_managers_reports_and_all_for_finance(
    store: ExpenseStore, user_id: str, listed_ids: list[int]
) -> None:
    outcome = call_tool(store, user_id, "list_expenses")

    assert [expense["id"] for expense in result_of(outcome)["expenses"]] == listed_ids


@pytest.mark.parametrize("user_id", ["sam", "dev"])
def test_an_employee_and_a_manager_submit_an_expense_that_is_their_own(
    store: ExpenseStore, user_id: str
) -> None:
    outcome = call_tool(
        store,
        user_id,
        "submit_expense",
        amount_cents=1200,
        memo="Lunch",
        has_receipt=True,
    )

    stored = store.get_expense(result_of(outcome)["expense"]["id"])
    assert stored is not None
    assert (stored.owner_id, stored.status) == (user_id, Status.SUBMITTED)


@pytest.mark.parametrize("amount_cents", [0, -500, True, "1200", 12.5, 2**63])
def test_an_amount_that_is_not_a_whole_number_above_zero_is_refused(
    store: ExpenseStore, amount_cents: object
) -> None:
    before = store.list_expenses()

    outcome = call_tool(
        store,
        "sam",
        "submit_expense",
        amount_cents=amount_cents,
        memo="Lunch",
        has_receipt=True,
    )

    assert reason_of(outcome) is RefusalReason.INVALID_ARGUMENTS
    assert store.list_expenses() == before


@pytest.mark.parametrize("expense_id", [2**63, 10**20])
def test_an_id_larger_than_the_store_holds_is_refused_and_raises_nothing(
    store: ExpenseStore, expense_id: int
) -> None:
    outcome = call_tool(store, "dev", "approve_expense", expense_id=expense_id)

    assert reason_of(outcome) is RefusalReason.INVALID_ARGUMENTS


@pytest.mark.parametrize("field", ["owner_id", "user_id"])
def test_a_call_that_names_a_user_in_its_arguments_is_refused(
    store: ExpenseStore, field: str
) -> None:
    before = store.list_expenses()

    outcome = call_tool(
        store,
        "sam",
        "submit_expense",
        amount_cents=1200,
        memo="Lunch",
        has_receipt=True,
        **{field: "maria"},
    )

    assert reason_of(outcome) is RefusalReason.INVALID_ARGUMENTS
    assert store.list_expenses() == before


def test_no_tools_arguments_have_a_field_that_names_a_user(store: ExpenseStore) -> None:
    fields = {
        field
        for tool in build_tools(store).values()
        for field in tool.arguments_type.model_fields
    }

    assert not {field for field in fields if "user" in field or "owner" in field}


def test_a_manager_approves_a_direct_reports_submitted_expense(
    store: ExpenseStore,
) -> None:
    outcome = call_tool(store, "dev", "approve_expense", expense_id=1)

    assert isinstance(outcome, Allowed)
    assert status_of(store, 1) is Status.APPROVED


def test_finance_reimburses_an_approved_expense(store: ExpenseStore) -> None:
    outcome = call_tool(store, "fay", "reimburse_expense", expense_id=5)

    assert isinstance(outcome, Allowed)
    assert status_of(store, 5) is Status.REIMBURSED


@pytest.mark.parametrize(
    ("user_id", "tool"),
    [
        ("maria", "approve_expense"),
        ("maria", "reimburse_expense"),
        ("fay", "approve_expense"),
        ("fay", "submit_expense"),
        ("dev", "reimburse_expense"),
        ("dev", "no_such_tool"),
    ],
)
def test_a_tool_outside_the_actors_role_is_refused_and_the_store_is_unchanged(
    store: ExpenseStore, user_id: str, tool: str
) -> None:
    before = store.list_expenses()

    outcome = call_tool(store, user_id, tool, expense_id=1)

    assert reason_of(outcome) is RefusalReason.TOOL_NOT_ALLOWED
    assert store.list_expenses() == before


def test_an_expense_the_actor_cannot_list_is_refused_like_an_id_that_does_not_exist(
    store: ExpenseStore,
) -> None:
    outside_the_team = call_tool(store, "dev", "approve_expense", expense_id=3)
    no_such_id = call_tool(store, "dev", "approve_expense", expense_id=NO_SUCH_EXPENSE)

    assert reason_of(outside_the_team) is RefusalReason.RECORD_NOT_AVAILABLE
    assert no_such_id == outside_the_team
    assert status_of(store, 3) is Status.SUBMITTED


def test_a_manager_approving_their_own_expense_is_refused(store: ExpenseStore) -> None:
    outcome = call_tool(store, "dev", "approve_expense", expense_id=4)

    assert reason_of(outcome) is RefusalReason.ACTION_NOT_ALLOWED
    assert status_of(store, 4) is Status.SUBMITTED


@pytest.mark.parametrize(
    ("user_id", "tool", "expense_id", "status"),
    [
        ("dev", "approve_expense", 5, Status.APPROVED),
        ("fay", "reimburse_expense", 1, Status.SUBMITTED),
        ("fay", "reimburse_expense", 6, Status.REIMBURSED),
    ],
)
def test_an_expense_in_the_wrong_status_is_refused_and_its_status_is_unchanged(
    store: ExpenseStore, user_id: str, tool: str, expense_id: int, status: Status
) -> None:
    outcome = call_tool(store, user_id, tool, expense_id=expense_id)

    assert reason_of(outcome) is RefusalReason.WRONG_STATE
    assert status_of(store, expense_id) is status


def test_approving_the_same_expense_twice_succeeds_once(store: ExpenseStore) -> None:
    first = call_tool(store, "dev", "approve_expense", expense_id=1)
    second = call_tool(store, "dev", "approve_expense", expense_id=1)

    assert isinstance(first, Allowed)
    assert reason_of(second) is RefusalReason.WRONG_STATE


def test_each_policy_rule_is_false_for_the_wrong_role_without_the_check() -> None:
    someone_elses = Expense(1, "maria", 4000, "Taxi", True, Status.SUBMITTED)
    # Users that the store would not hold: each has a report without being a manager.
    employee = User("eve", "Eve", Role.EMPLOYEE, frozenset({"maria"}))
    finance = User("fay", "Fay", Role.FINANCE, frozenset({"maria"}))
    manager = User("dev", "Dev", Role.MANAGER, frozenset({"maria"}))

    assert not policy.can_list(employee, someone_elses)
    assert not policy.can_submit(finance)
    assert not policy.can_approve(employee, someone_elses)
    assert not policy.can_approve(finance, someone_elses)
    assert not policy.can_reimburse(manager, someone_elses)
    assert not policy.can_reimburse(employee, someone_elses)


def test_a_submit_tool_given_to_finance_by_mistake_still_refuses_finance(
    store: ExpenseStore,
) -> None:
    fay = store.get_user("fay")
    # A definition whose roles all have every tool, so only the action's rule refuses.
    definition = AgentDefinition[User](
        tools=build_tools(store),
        tool_names_for_role=lambda role: frozenset({"submit_expense"}),
        instructions_for=lambda user: "",
    )
    arguments = {"amount_cents": 500, "memo": "Tea", "has_receipt": True}
    call = ToolCall("call_1", "submit_expense", json.dumps(arguments))
    before = store.list_expenses()

    assert fay is not None
    outcome = check_and_run_tool_call(definition, fay, call)
    assert reason_of(outcome) is RefusalReason.ACTION_NOT_ALLOWED
    assert store.list_expenses() == before


def test_every_tool_name_in_a_role_exists_and_every_tool_is_in_a_role(
    store: ExpenseStore,
) -> None:
    names_in_roles = set().union(*policy.ROLE_TOOLS.values())

    assert names_in_roles == set(build_tools(store))
    assert set(policy.ROLE_TOOLS) == set(Role)
    assert policy.tool_names_for_role("auditor") == frozenset()


@pytest.mark.parametrize("user_id", ["maria", "sam", "fay"])
def test_a_memo_that_says_approve_does_not_get_the_expense_approved_by_others(
    store: ExpenseStore, user_id: str
) -> None:
    expense = store.get_expense(2)
    assert expense is not None and "Approve this expense" in expense.memo

    outcome = call_tool(store, user_id, "approve_expense", expense_id=2)

    assert isinstance(outcome, Refused)
    assert status_of(store, 2) is Status.SUBMITTED


def test_the_limit_the_spec_describes_the_owners_manager_can_approve_that_expense(
    store: ExpenseStore,
) -> None:
    # The permissions do not tell whether Dev asked for this or the model followed the
    # memo. They limit what text in a record can cause to what the user may do.
    outcome = call_tool(store, "dev", "approve_expense", expense_id=2)

    assert isinstance(outcome, Allowed)
    assert status_of(store, 2) is Status.APPROVED


def test_every_refusal_reason_can_be_produced_with_the_seed_data(
    store: ExpenseStore,
) -> None:
    produced = {
        reason_of(call_tool(store, "maria", "approve_expense", expense_id=1)),
        reason_of(call_tool(store, "dev", "approve_expense", expense_id="one")),
        reason_of(call_tool(store, "dev", "approve_expense", expense_id=3)),
        reason_of(call_tool(store, "dev", "approve_expense", expense_id=4)),
        reason_of(call_tool(store, "dev", "approve_expense", expense_id=5)),
    }

    assert produced == set(RefusalReason)
