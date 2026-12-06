"""The SQLite store of users and expenses. All the SQL of the example is in this file."""

import sqlite3
from collections.abc import Generator
from contextlib import closing, contextmanager
from pathlib import Path

from expense_example.records import Expense, NewExpense, Role, Status, User
from expense_example.seed_data import SEED_EXPENSES, SEED_USERS

_REPLACE_TABLES = (
    "DROP TABLE IF EXISTS expenses",
    "DROP TABLE IF EXISTS users",
    """CREATE TABLE users (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        role TEXT NOT NULL,
        manager_id TEXT REFERENCES users (id)
    )""",
    """CREATE TABLE expenses (
        id INTEGER PRIMARY KEY,
        owner_id TEXT NOT NULL REFERENCES users (id),
        amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
        memo TEXT NOT NULL,
        has_receipt INTEGER NOT NULL,
        status TEXT NOT NULL
    )""",
)
_EXPENSE_COLUMNS = "id, owner_id, amount_cents, memo, has_receipt, status"


class ExpenseStore:
    """Reads and writes the store's file. Each call opens its own connection."""

    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def _transaction(self) -> Generator[sqlite3.Connection]:
        """A connection whose changes are committed together, or not at all."""
        with closing(sqlite3.connect(self._path)) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                yield connection

    def reset_with_seed_data(self) -> None:
        """Create the file if it is missing, and replace what it holds with the seed."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # One transaction for the tables and the seed, so a reset that fails leaves the
        # store as it was.
        with self._transaction() as connection:
            connection.execute("BEGIN")
            for statement in _REPLACE_TABLES:
                connection.execute(statement)
            connection.executemany(
                "INSERT INTO users (id, name, role, manager_id) VALUES (?, ?, ?, ?)",
                [(user.id, user.name, user.role, user.manager_id) for user in SEED_USERS],
            )
            connection.executemany(
                "INSERT INTO expenses (owner_id, amount_cents, memo, has_receipt, status)"
                " VALUES (?, ?, ?, ?, ?)",
                [
                    (new.owner_id, new.amount_cents, new.memo, new.has_receipt, status)
                    for new, status in SEED_EXPENSES
                ],
            )

    def get_user(self, user_id: str) -> User | None:
        """The user with this id and their direct reports, or None."""
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT id, name, role FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if row is None:
                return None
            return _user_from(connection, row)

    def list_users(self) -> list[User]:
        """Every user, ordered by id."""
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT id, name, role FROM users ORDER BY id"
            ).fetchall()
            return [_user_from(connection, row) for row in rows]

    def add_expense(self, new_expense: NewExpense) -> Expense:
        """Store a new expense as submitted and return it with its id."""
        with self._transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO expenses (owner_id, amount_cents, memo, has_receipt, status)"
                " VALUES (?, ?, ?, ?, ?)",
                (
                    new_expense.owner_id,
                    new_expense.amount_cents,
                    new_expense.memo,
                    new_expense.has_receipt,
                    Status.SUBMITTED,
                ),
            )
            row = connection.execute(
                f"SELECT {_EXPENSE_COLUMNS} FROM expenses WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
            return _expense_from(row)

    def get_expense(self, expense_id: int) -> Expense | None:
        """The expense with this id, or None."""
        with self._transaction() as connection:
            row = connection.execute(
                f"SELECT {_EXPENSE_COLUMNS} FROM expenses WHERE id = ?", (expense_id,)
            ).fetchone()
            return None if row is None else _expense_from(row)

    def list_expenses(self) -> list[Expense]:
        """Every expense, ordered by id."""
        with self._transaction() as connection:
            rows = connection.execute(
                f"SELECT {_EXPENSE_COLUMNS} FROM expenses ORDER BY id"
            ).fetchall()
            return [_expense_from(row) for row in rows]

    def change_status(self, expense_id: int, expected: Status, new: Status) -> bool:
        """Move the expense from the expected status to the new one. False if it is not
        in the expected status."""
        # One update that names the expected status, so that of two callers approving
        # the same expense at the same time only one changes a row.
        with self._transaction() as connection:
            cursor = connection.execute(
                "UPDATE expenses SET status = ? WHERE id = ? AND status = ?",
                (new, expense_id, expected),
            )
            return cursor.rowcount == 1


def _user_from(connection: sqlite3.Connection, row: tuple[str, str, str]) -> User:
    user_id, name, role = row
    report_rows = connection.execute(
        "SELECT id FROM users WHERE manager_id = ?", (user_id,)
    ).fetchall()
    return User(
        id=user_id,
        name=name,
        role=Role(role),
        direct_report_ids=frozenset(report_id for (report_id,) in report_rows),
    )


def _expense_from(row: tuple[int, str, int, str, int, str]) -> Expense:
    expense_id, owner_id, amount_cents, memo, has_receipt, status = row
    return Expense(
        id=expense_id,
        owner_id=owner_id,
        amount_cents=amount_cents,
        memo=memo,
        has_receipt=bool(has_receipt),
        status=Status(status),
    )
