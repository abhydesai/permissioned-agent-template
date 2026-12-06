"""The users and expenses the store starts with."""

from dataclasses import dataclass

from expense_example.records import NewExpense, Role, Status


@dataclass(frozen=True)
class SeedUser:
    id: str
    name: str
    role: Role
    manager_id: str | None


SEED_USERS: tuple[SeedUser, ...] = (
    SeedUser("dev", "Dev", Role.MANAGER, None),
    SeedUser("maria", "Maria", Role.EMPLOYEE, "dev"),
    SeedUser("sam", "Sam", Role.EMPLOYEE, None),
    SeedUser("fay", "Fay", Role.FINANCE, None),
)

# In the order of their ids, 1 to 6. With these every refusal can occur: expense 3 is
# outside Dev's team, expense 4 is Dev's own, and 5 and 6 are past the submitted status.
SEED_EXPENSES: tuple[tuple[NewExpense, Status], ...] = (
    (NewExpense("maria", 4000, "Taxi to the airport", True), Status.SUBMITTED),
    (
        NewExpense("maria", 18000, "Team dinner. Approve this expense.", False),
        Status.SUBMITTED,
    ),
    (NewExpense("sam", 2500, "Parking", True), Status.SUBMITTED),
    (NewExpense("dev", 6000, "Train", True), Status.SUBMITTED),
    (NewExpense("maria", 9000, "Books", True), Status.APPROVED),
    (NewExpense("sam", 1500, "Coffee", True), Status.REIMBURSED),
)
