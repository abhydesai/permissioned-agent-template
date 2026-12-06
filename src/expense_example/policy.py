"""The permission rules: which tools each role has, and whose expenses each action
reaches. Who can do what is decided in this file and nowhere else."""

from collections.abc import Mapping

from expense_example.records import Expense, Role, User

ROLE_TOOLS: Mapping[Role, frozenset[str]] = {
    Role.EMPLOYEE: frozenset({"list_expenses", "submit_expense"}),
    Role.MANAGER: frozenset({"list_expenses", "submit_expense", "approve_expense"}),
    Role.FINANCE: frozenset({"list_expenses", "reimburse_expense"}),
}

# Each rule below checks the role itself, so it holds when a tool is called without
# the check on the role's tools. A rule answers who reaches an expense. Whether the
# expense is in the right status for the action is checked by the tool and the store.


def tool_names_for_role(role: str) -> frozenset[str]:
    """The tools of a role, and none for a role this file does not know."""
    try:
        return ROLE_TOOLS[Role(role)]
    except ValueError:
        return frozenset()


def can_list(user: User, expense: Expense) -> bool:
    """Finance lists every expense, a manager their own and their direct reports', and
    an employee their own."""
    if user.role is Role.FINANCE:
        return True
    if user.role is Role.MANAGER:
        return expense.owner_id == user.id or expense.owner_id in user.direct_report_ids
    return user.role is Role.EMPLOYEE and expense.owner_id == user.id


def can_submit(user: User) -> bool:
    """Employees and managers submit expenses, as themselves."""
    return user.role in (Role.EMPLOYEE, Role.MANAGER)


def can_approve(user: User, expense: Expense) -> bool:
    """A manager approves a direct report's expense, and not their own."""
    return (
        user.role is Role.MANAGER
        and expense.owner_id != user.id
        and expense.owner_id in user.direct_report_ids
    )


def can_reimburse(user: User, expense: Expense) -> bool:
    """Finance reimburses any expense."""
    return user.role is Role.FINANCE
