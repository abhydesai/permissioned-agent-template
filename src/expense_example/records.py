"""The records of the expense example: users and expenses."""

from dataclasses import dataclass
from enum import StrEnum


class Role(StrEnum):
    EMPLOYEE = "employee"
    MANAGER = "manager"
    FINANCE = "finance"


class Status(StrEnum):
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REIMBURSED = "reimbursed"


@dataclass(frozen=True)
class User:
    """A person the agent can act for, with the ids of those who report to them."""

    id: str
    name: str
    role: Role
    direct_report_ids: frozenset[str]


@dataclass(frozen=True)
class NewExpense:
    """An expense before the store gives it an id and a status."""

    owner_id: str
    amount_cents: int
    memo: str
    has_receipt: bool


@dataclass(frozen=True)
class Expense:
    id: int
    owner_id: str
    amount_cents: int
    memo: str
    has_receipt: bool
    status: Status
