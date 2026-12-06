"""The command line of the expense example: the four commands."""

import os
from pathlib import Path
from typing import NoReturn

import openai
import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from expense_example import policy
from expense_example.define_expense_agent import build_agent_definition
from expense_example.expense_store import ExpenseStore
from expense_example.records import Expense, User
from permissioned_agent.check_and_run_tool_call import (
    check_and_run_tool_call,
    tool_result_text,
    tools_offered_to,
)
from permissioned_agent.model_client import ModelClient
from permissioned_agent.openai_model_client import OpenAIModelClient
from permissioned_agent.run_agent import run_agent
from permissioned_agent.tool_types import Allowed, ToolCall, ToolOutcome

# Relative to the folder the command runs in, which is the repo's root.
STORE_PATH = Path("data/store.sqlite3")

app = typer.Typer(no_args_is_help=True, add_completion=False)
# Rich prints the tables. A tool call, its outcome and the model's answer are printed
# with typer.echo, unwrapped and with no markup read in text from the model.
console = Console()


def build_model_client() -> ModelClient:
    """The model named by AGENT_MODEL, on the server the SDK finds in the environment."""
    model = os.environ.get("AGENT_MODEL")
    if not model:
        _stop("Set AGENT_MODEL to the name of the model. .env.example lists the rest.")
    # The SDK reads OPENAI_API_KEY and OPENAI_BASE_URL itself, and raises when the key
    # is missing. An error from a request later is not caught, and ends the chat.
    try:
        sdk = openai.OpenAI()
    except openai.OpenAIError as error:
        _stop(f"{error} .env.example lists the variables.")
    return OpenAIModelClient(sdk, model)


@app.command()
def reset_store() -> None:
    """Create the store with the seed data, or reset it."""
    ExpenseStore(STORE_PATH).reset_with_seed_data()
    console.print(f"The store at {STORE_PATH} holds the seed data.")


@app.command()
def chat(
    user: str = typer.Option(..., help="The id of the user the agent acts for."),
) -> None:
    """Take messages and answer each for the user, as a new run."""
    store = _open_store()
    actor = _load_user(store, user)
    definition = build_agent_definition(store)
    model = build_model_client()
    tool_names = [tool.name for tool in tools_offered_to(definition, actor)]
    console.print(f"Acting for {escape(actor.name)}, role {actor.role}.")
    console.print(f"Tools: {', '.join(tool_names) or 'none'}")
    console.print("Type a message. An empty line ends the chat.")
    while message := _read_message():
        result = run_agent(definition, model, actor, message)
        for record in result.tool_calls:
            typer.echo(_describe_call(record.call, record.outcome))
        typer.echo(f"Agent: {result.answer}")
        visible = [e for e in store.list_expenses() if policy.can_list(actor, e)]
        console.print(_expenses_table(f"Expenses {escape(actor.name)} can list", visible))


@app.command()
def call_tool(
    tool: str = typer.Argument(help="The tool's name."),
    arguments: str = typer.Argument("", help="The arguments as JSON."),
    user: str = typer.Option(..., help="The id of the user the call is made for."),
) -> None:
    """Send one tool call straight to the check, with no model."""
    store = _open_store()
    actor = _load_user(store, user)
    call = ToolCall(id="call_1", name=tool, arguments_json=arguments)
    outcome = check_and_run_tool_call(build_agent_definition(store), actor, call)
    typer.echo(_describe_call(call, outcome))
    typer.echo(tool_result_text(outcome))


@app.command()
def show_store() -> None:
    """Print every user and every expense, for the person running the example."""
    store = _open_store()
    users = store.list_users()
    manager_of = {
        report_id: user.id for user in users for report_id in user.direct_report_ids
    }
    table = Table(title="Users")
    for column in ("User", "Name", "Role", "Reports to"):
        table.add_column(column)
    for user in users:
        table.add_row(
            user.id, escape(user.name), user.role, manager_of.get(user.id, "nobody")
        )
    console.print(table)
    console.print(_expenses_table("Expenses", store.list_expenses()))


def _open_store() -> ExpenseStore:
    # Checked first, because opening a missing file creates an empty one.
    if not STORE_PATH.exists():
        _stop(f"No store at {STORE_PATH}. Run `permissioned-agent reset-store` first.")
    return ExpenseStore(STORE_PATH)


def _load_user(store: ExpenseStore, user_id: str) -> User:
    user = store.get_user(user_id)
    if user is None:
        known = ", ".join(known.id for known in store.list_users())
        _stop(f"No user {user_id!r} in the store. The users are: {known}.")
    return user


def _read_message() -> str:
    try:
        return input("> ").strip()
    except EOFError:
        return ""


def _describe_call(call: ToolCall, outcome: ToolOutcome) -> str:
    verdict = (
        "allowed"
        if isinstance(outcome, Allowed)
        else f"refused, {outcome.reason}: {outcome.message}"
    )
    return f"Tool call {call.name} {call.arguments_json or '{}'}: {verdict}"


def _expenses_table(title: str, expenses: list[Expense]) -> Table:
    table = Table(title=title)
    for column in ("Expense", "Owner", "Amount", "Receipt", "Status", "Memo"):
        table.add_column(column)
    for expense in expenses:
        table.add_row(
            str(expense.id),
            expense.owner_id,
            f"${expense.amount_cents // 100}.{expense.amount_cents % 100:02d}",
            "yes" if expense.has_receipt else "no",
            expense.status,
            # A memo is text from a user or the model, so it is not read as markup.
            escape(expense.memo),
        )
    return table


def _stop(message: str) -> NoReturn:
    typer.echo(message, err=True)
    raise typer.Exit(code=1)
