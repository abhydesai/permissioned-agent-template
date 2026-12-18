"""The four tools of the expense example and the types of their arguments."""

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
    ToolOnManyRecords,
    ToolOnNoRecord,
    ToolOnOneRecord,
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
    # Each tool names the policy's rules for its records. The check asks them before
    # the tool runs, so no function below asks a rule itself.

    def list_expenses(
        user: User, arguments: ListExpensesArguments, visible: list[Expense]
    ) -> ToolOutcome:
        return Allowed({"expenses": [_as_json(expense) for expense in visible]})

    def submit_expense(user: User, arguments: SubmitExpenseArguments) -> ToolOutcome:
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

    def approve_expense(
        user: User, arguments: ApproveExpenseArguments, expense: Expense
    ) -> ToolOutcome:
        return _move_expense(store, expense, Status.SUBMITTED, Status.APPROVED)

    def reimburse_expense(
        user: User, arguments: ReimburseExpenseArguments, expense: Expense
    ) -> ToolOutcome:
        return _move_expense(store, expense, Status.APPROVED, Status.REIMBURSED)

    # An expense the user cannot list gets the refusal of an id that does not exist.
    not_available = "No expense with this id is available to this user."
    tools: list[Tool[User, Any]] = [
        ToolOnManyRecords(
            name="list_expenses",
            description="List the expenses this user can see.",
            arguments_type=ListExpensesArguments,
            load_records=lambda user, arguments: store.list_expenses(),
            reaches=policy.can_list,
            run=list_expenses,
        ),
        ToolOnNoRecord(
            name="submit_expense",
            description="Submit a new expense for this user.",
            arguments_type=SubmitExpenseArguments,
            may_act=policy.can_submit,
            action_not_allowed_message="This user may not submit an expense.",
            run=submit_expense,
        ),
        ToolOnOneRecord(
            name="approve_expense",
            description="Approve a submitted expense.",
            arguments_type=ApproveExpenseArguments,
            load_record=lambda arguments: store.get_expense(arguments.expense_id),
            reaches=policy.can_list,
            may_act=policy.can_approve,
            record_not_available_message=not_available,
            action_not_allowed_message=lambda arguments: (
                f"This user may not approve expense {arguments.expense_id}."
            ),
            run=approve_expense,
        ),
        ToolOnOneRecord(
            name="reimburse_expense",
            description="Reimburse an approved expense.",
            arguments_type=ReimburseExpenseArguments,
            load_record=lambda arguments: store.get_expense(arguments.expense_id),
            reaches=policy.can_list,
            may_act=policy.can_reimburse,
            record_not_available_message=not_available,
            action_not_allowed_message=lambda arguments: (
                f"This user may not reimburse expense {arguments.expense_id}."
            ),
            run=reimburse_expense,
        ),
    ]
    return {tool.name: tool for tool in tools}


def _move_expense(
    store: ExpenseStore, expense: Expense, expected: Status, new: Status
) -> ToolOutcome:
    """Move an expense the check let through to its next status."""
    # A status is not a permission, so it is checked here and not by a rule.
    if not store.change_status(expense.id, expected, new):
        return Refused(
            RefusalReason.WRONG_STATE,
            f"Only an expense that is {expected} can be moved to {new}.",
        )
    return Allowed({"expense_id": expense.id, "status": new})


def _as_json(expense: Expense) -> dict[str, JsonValue]:
    return asdict(expense)
