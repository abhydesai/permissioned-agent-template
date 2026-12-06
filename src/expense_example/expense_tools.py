"""The four tools of the expense example and the types of their arguments."""

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from expense_example import policy
from expense_example.expense_store import ExpenseStore
from expense_example.records import Expense, NewExpense, Status, User
from permissioned_agent.tool_types import (
    Allowed,
    RefusalReason,
    Refused,
    Tool,
    ToolOutcome,
)

# No argument type has a field that names a user. The user of a tool is the one the
# program passes to it.

# SQLite holds an integer in 8 bytes and raises on a larger one, so a larger number is
# refused with the arguments.
_LARGEST_STORED_INTEGER = 2**63 - 1


class ListExpensesArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SubmitExpenseArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount_cents: int = Field(
        gt=0, le=_LARGEST_STORED_INTEGER, description="The amount in whole cents."
    )
    memo: str = Field(description="What the expense was for.")
    has_receipt: bool = Field(description="Whether there is a receipt.")


class ApproveExpenseArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expense_id: int = Field(
        ge=1, le=_LARGEST_STORED_INTEGER, description="The id of the expense to approve."
    )


class ReimburseExpenseArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expense_id: int = Field(
        ge=1,
        le=_LARGEST_STORED_INTEGER,
        description="The id of the expense to reimburse.",
    )


def build_tools(store: ExpenseStore) -> dict[str, Tool[User, Any]]:
    """The four tools by name, each reading and writing this store."""

    def list_expenses(user: User, arguments: ListExpensesArguments) -> ToolOutcome:
        visible = [
            expense for expense in store.list_expenses() if policy.can_list(user, expense)
        ]
        return Allowed({"expenses": [_as_json(expense) for expense in visible]})

    def submit_expense(user: User, arguments: SubmitExpenseArguments) -> ToolOutcome:
        if not policy.can_submit(user):
            return Refused(
                RefusalReason.ACTION_NOT_ALLOWED, "This user may not submit an expense."
            )
        # The owner is the user of the run. The arguments cannot name another.
        expense = store.add_expense(
            NewExpense(
                owner_id=user.id,
                amount_cents=arguments.amount_cents,
                memo=arguments.memo,
                has_receipt=arguments.has_receipt,
            )
        )
        return Allowed({"expense": _as_json(expense)})

    def approve_expense(user: User, arguments: ApproveExpenseArguments) -> ToolOutcome:
        return _move_expense(
            store,
            user,
            arguments.expense_id,
            may_act=policy.can_approve,
            action="approve",
            expected=Status.SUBMITTED,
            new=Status.APPROVED,
        )

    def reimburse_expense(
        user: User, arguments: ReimburseExpenseArguments
    ) -> ToolOutcome:
        return _move_expense(
            store,
            user,
            arguments.expense_id,
            may_act=policy.can_reimburse,
            action="reimburse",
            expected=Status.APPROVED,
            new=Status.REIMBURSED,
        )

    tools: list[Tool[User, Any]] = [
        Tool(
            "list_expenses",
            "List the expenses this user can see.",
            ListExpensesArguments,
            list_expenses,
        ),
        Tool(
            "submit_expense",
            "Submit a new expense for this user.",
            SubmitExpenseArguments,
            submit_expense,
        ),
        Tool(
            "approve_expense",
            "Approve a submitted expense.",
            ApproveExpenseArguments,
            approve_expense,
        ),
        Tool(
            "reimburse_expense",
            "Reimburse an approved expense.",
            ReimburseExpenseArguments,
            reimburse_expense,
        ),
    ]
    return {tool.name: tool for tool in tools}


def _move_expense(
    store: ExpenseStore,
    user: User,
    expense_id: int,
    *,
    may_act: Callable[[User, Expense], bool],
    action: str,
    expected: Status,
    new: Status,
) -> ToolOutcome:
    """Move an expense to its next status when the user reaches it and may act on it."""
    expense = store.get_expense(expense_id)
    # An expense the user cannot list gets the refusal of an id that does not exist,
    # so a refusal does not reveal whether an expense outside the user's reach exists.
    if expense is None or not policy.can_list(user, expense):
        return Refused(
            RefusalReason.RECORD_NOT_AVAILABLE,
            "No expense with this id is available to this user.",
        )
    if not may_act(user, expense):
        return Refused(
            RefusalReason.ACTION_NOT_ALLOWED,
            f"This user may not {action} expense {expense_id}.",
        )
    if not store.change_status(expense_id, expected, new):
        return Refused(
            RefusalReason.WRONG_STATE,
            f"Only an expense that is {expected} can be moved to {new}.",
        )
    return Allowed({"expense_id": expense_id, "status": new})


def _as_json(expense: Expense) -> dict[str, JsonValue]:
    return asdict(expense)
