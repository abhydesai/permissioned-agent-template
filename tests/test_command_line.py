"""The four commands, run through Typer's test runner in a temporary folder, with a
scripted model in place of a real one."""

from pathlib import Path

import pytest
from typer.testing import CliRunner

from expense_example import command_line
from expense_example.expense_store import ExpenseStore
from expense_example.records import Status
from tests.scripted_model import ScriptedModel, calls

runner = CliRunner()


@pytest.fixture
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ExpenseStore:
    """The seed store, created by `reset-store` in a temporary folder."""
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(command_line.app, ["reset-store"])
    assert result.exit_code == 0, result.output
    return ExpenseStore(tmp_path / command_line.STORE_PATH)


def test_reset_store_creates_the_seed_store(store: ExpenseStore) -> None:
    assert [user.id for user in store.list_users()] == ["dev", "fay", "maria", "sam"]
    assert [expense.id for expense in store.list_expenses()] == [1, 2, 3, 4, 5, 6]


def test_call_tool_as_an_employee_approving_prints_the_refusal_and_changes_nothing(
    store: ExpenseStore,
) -> None:
    before = store.list_expenses()

    result = runner.invoke(
        command_line.app,
        ["call-tool", "--user", "maria", "approve_expense", '{"expense_id": 1}'],
    )

    assert result.exit_code == 0, result.output
    assert "tool_not_allowed" in result.output
    assert store.list_expenses() == before


def test_chat_prints_only_the_expenses_its_user_can_list(
    store: ExpenseStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = ScriptedModel(calls(("list_expenses", "{}")), answer="Here they are.")
    monkeypatch.setattr(command_line, "build_model_client", lambda: model)

    result = runner.invoke(
        command_line.app, ["chat", "--user", "maria"], input="list my expenses\n"
    )

    assert result.exit_code == 0, result.output
    assert "Here they are." in result.output
    # Maria's expenses are 1, 2 and 5. Sam's parking and Dev's train are not hers.
    assert "Books" in result.output
    assert "Parking" not in result.output and "Train" not in result.output


def test_chat_prints_a_refused_call_with_its_reason_and_changes_nothing(
    store: ExpenseStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = ScriptedModel(calls(("approve_expense", '{"expense_id": 3}')))
    monkeypatch.setattr(command_line, "build_model_client", lambda: model)

    result = runner.invoke(
        command_line.app, ["chat", "--user", "dev"], input="approve expense 3\n"
    )

    assert result.exit_code == 0, result.output
    assert "refused, record_not_available" in result.output
    expense = store.get_expense(3)
    assert expense is not None and expense.status is Status.SUBMITTED


def test_a_command_before_reset_store_stops_and_creates_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(command_line.app, ["show-store"])

    assert result.exit_code == 1
    assert not (tmp_path / command_line.STORE_PATH).exists()


def test_chat_without_agent_model_stops_before_any_request(
    store: ExpenseStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("AGENT_MODEL", raising=False)

    result = runner.invoke(command_line.app, ["chat", "--user", "dev"], input="hi\n")

    assert result.exit_code == 1
    assert "AGENT_MODEL" in result.output
