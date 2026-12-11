import asyncio
import json
import math
import os
import random
import sqlite3
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import aiosqlite
from fastmcp import FastMCP


mcp = FastMCP("fastmcp")


def _default_database_path() -> Path:
    data_directory = Path(
        os.environ.get("LOCALAPPDATA")
        or os.environ.get("XDG_DATA_HOME")
        or Path.home() / ".local" / "share"
    )
    return data_directory / "remotemcp" / "expenses.db"


DATABASE_PATH = (
    Path(os.environ["EXPENSE_DB_PATH"]).expanduser()
    if "EXPENSE_DB_PATH" in os.environ
    else _default_database_path()
)


def _database_access_message() -> str:
    return (
        f"Cannot write to the expense database at '{DATABASE_PATH}'. "
        "Grant the remote server process write access to this location or set "
        "EXPENSE_DB_PATH to a writable database file."
    )


@asynccontextmanager
async def _database() -> AsyncGenerator[aiosqlite.Connection, None]:
    try:
        await asyncio.to_thread(
            DATABASE_PATH.parent.mkdir, parents=True, exist_ok=True
        )
    except OSError as error:
        raise PermissionError(_database_access_message()) from error

    try:
        async with aiosqlite.connect(DATABASE_PATH) as db:
            db.row_factory = aiosqlite.Row
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS expense (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    subcategory TEXT NOT NULL,
                    expense_name TEXT NOT NULL,
                    amount REAL NOT NULL,
                    purchase_date TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                )
                """
            )
            cursor = await db.execute("PRAGMA table_info(expense)")
            columns = {row["name"] for row in await cursor.fetchall()}
            if "amount" not in columns:
                await db.execute("ALTER TABLE expense ADD COLUMN amount REAL")
            if "purchase_date" not in columns:
                await db.execute("ALTER TABLE expense ADD COLUMN purchase_date TEXT")
            await db.commit()
            yield db
    except aiosqlite.OperationalError as error:
        error_code = error.sqlite_errorcode
        if error_code is not None and error_code & 0xFF in {
            sqlite3.SQLITE_CANTOPEN,
            sqlite3.SQLITE_READONLY,
        }:
            raise PermissionError(_database_access_message()) from error
        raise


async def _fetch_expense(
    db: aiosqlite.Connection, expense_id: int
) -> dict[str, int | float | str | None] | None:
    cursor = await db.execute(
        "SELECT id, category, subcategory, expense_name, amount, purchase_date, "
        "note, created_at, updated_at "
        "FROM expense WHERE id = ?",
        (expense_id,),
    )
    row = await cursor.fetchone()
    return dict(row) if row is not None else None


def _validate_expense_fields(
    category: str, subcategory: str, expense_name: str
) -> tuple[str, str, str]:
    fields = {
        "category": category.strip(),
        "subcategory": subcategory.strip(),
        "expense_name": expense_name.strip(),
    }
    empty_fields = [name for name, value in fields.items() if not value]
    if empty_fields:
        raise ValueError(f"{', '.join(empty_fields)} must not be empty.")
    return fields["category"], fields["subcategory"], fields["expense_name"]


def _validate_amount(amount: float) -> float:
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError("amount must be a finite number greater than zero.")
    return amount


def _validate_purchase_date(purchase_date: str) -> str:
    value = purchase_date.strip()
    try:
        parsed_date = date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(
            "purchase_date must be a valid date in YYYY-MM-DD format."
        ) from error
    if parsed_date.isoformat() != value:
        raise ValueError("purchase_date must use YYYY-MM-DD format.")
    return value


@mcp.tool
async def add_expense(
    category: str,
    subcategory: str,
    expense_name: str,
    amount: float,
    purchase_date: str,
    note: str = "",
) -> dict[str, int | float | str | None]:
    """Create an expense and return it with its ID and timestamps."""
    category, subcategory, expense_name = _validate_expense_fields(
        category, subcategory, expense_name
    )
    amount = _validate_amount(amount)
    purchase_date = _validate_purchase_date(purchase_date)
    async with _database() as db:
        cursor = await db.execute(
            "INSERT INTO expense "
            "(category, subcategory, expense_name, amount, purchase_date, note) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (category, subcategory, expense_name, amount, purchase_date, note.strip()),
        )
        await db.commit()
        if cursor.lastrowid is None:
            raise RuntimeError("SQLite did not return an ID for the new expense.")
        expense = await _fetch_expense(db, cursor.lastrowid)
        if expense is None:
            raise RuntimeError("The new expense could not be retrieved.")
        return expense


@mcp.tool
async def list_expenses(
    category: str | None = None,
) -> list[dict[str, int | float | str | None]]:
    """List expenses, optionally filtering by an exact category."""
    async with _database() as db:
        if category is None:
            cursor = await db.execute(
                "SELECT id, category, subcategory, expense_name, amount, purchase_date, "
                "note, created_at, updated_at "
                "FROM expense ORDER BY id"
            )
        else:
            category = category.strip()
            if not category:
                raise ValueError("category must not be empty.")
            cursor = await db.execute(
                "SELECT id, category, subcategory, expense_name, amount, purchase_date, "
                "note, created_at, updated_at "
                "FROM expense WHERE category = ? ORDER BY id",
                (category,),
            )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


@mcp.tool
async def get_expense(expense_id: int) -> dict[str, int | float | str | None]:
    """Get an expense by its ID."""
    async with _database() as db:
        expense = await _fetch_expense(db, expense_id)
        if expense is None:
            raise ValueError(f"Expense with ID {expense_id} was not found.")
        return expense


@mcp.tool
async def update_expense(
    expense_id: int,
    category: str,
    subcategory: str,
    expense_name: str,
    amount: float,
    purchase_date: str,
    note: str = "",
) -> dict[str, int | float | str | None]:
    """Replace an expense's fields and update its updated_at timestamp."""
    category, subcategory, expense_name = _validate_expense_fields(
        category, subcategory, expense_name
    )
    amount = _validate_amount(amount)
    purchase_date = _validate_purchase_date(purchase_date)
    async with _database() as db:
        cursor = await db.execute(
            """
            UPDATE expense
            SET category = ?, subcategory = ?, expense_name = ?, amount = ?,
                purchase_date = ?, note = ?,
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
            """,
            (
                category,
                subcategory,
                expense_name,
                amount,
                purchase_date,
                note.strip(),
                expense_id,
            ),
        )
        if cursor.rowcount == 0:
            raise ValueError(f"Expense with ID {expense_id} was not found.")
        await db.commit()
        expense = await _fetch_expense(db, expense_id)
        if expense is None:
            raise RuntimeError("The updated expense could not be retrieved.")
        return expense


@mcp.tool
async def delete_expense(expense_id: int) -> dict[str, int | bool]:
    """Delete an expense by its ID."""
    async with _database() as db:
        cursor = await db.execute("DELETE FROM expense WHERE id = ?", (expense_id,))
        if cursor.rowcount == 0:
            raise ValueError(f"Expense with ID {expense_id} was not found.")
        await db.commit()
        return {"deleted": True, "id": expense_id}


@mcp.tool
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


@mcp.tool
def random_number(min_value: int, max_value: int = 100) -> int:
    """Generate a random number between min_value and max_value."""
    return random.randint(min_value, max_value)


@mcp.resource("info://server")
def server_info() -> str:
    """Return server information."""
    info = {
        "name": "My FastMCP Server",
        "version": "1.0.0",
        "description": "A simple FastMCP server example.",
    }
    return json.dumps(info)


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)
