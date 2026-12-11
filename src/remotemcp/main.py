import json
import os
import random
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite
from fastmcp import FastMCP


mcp = FastMCP("fastmcp")
DATABASE_PATH = Path(os.environ.get("EXPENSE_DB_PATH", "expenses.db"))


@asynccontextmanager
async def _database() -> AsyncGenerator[aiosqlite.Connection, None]:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS expense (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                subcategory TEXT NOT NULL,
                expense_name TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            )
            """
        )
        await db.commit()
        yield db


async def _fetch_expense(
    db: aiosqlite.Connection, expense_id: int
) -> dict[str, int | str] | None:
    cursor = await db.execute(
        "SELECT id, category, subcategory, expense_name, note, created_at, updated_at "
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


@mcp.tool
async def add_expense(
    category: str, subcategory: str, expense_name: str, note: str = ""
) -> dict[str, int | str]:
    """Create an expense and return it with its ID and timestamps."""
    category, subcategory, expense_name = _validate_expense_fields(
        category, subcategory, expense_name
    )
    async with _database() as db:
        cursor = await db.execute(
            "INSERT INTO expense (category, subcategory, expense_name, note) "
            "VALUES (?, ?, ?, ?)",
            (category, subcategory, expense_name, note.strip()),
        )
        await db.commit()
        if cursor.lastrowid is None:
            raise RuntimeError("SQLite did not return an ID for the new expense.")
        expense = await _fetch_expense(db, cursor.lastrowid)
        if expense is None:
            raise RuntimeError("The new expense could not be retrieved.")
        return expense


@mcp.tool
async def list_expenses(category: str | None = None) -> list[dict[str, int | str]]:
    """List expenses, optionally filtering by an exact category."""
    async with _database() as db:
        if category is None:
            cursor = await db.execute(
                "SELECT id, category, subcategory, expense_name, note, created_at, updated_at "
                "FROM expense ORDER BY id"
            )
        else:
            category = category.strip()
            if not category:
                raise ValueError("category must not be empty.")
            cursor = await db.execute(
                "SELECT id, category, subcategory, expense_name, note, created_at, updated_at "
                "FROM expense WHERE category = ? ORDER BY id",
                (category,),
            )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


@mcp.tool
async def get_expense(expense_id: int) -> dict[str, int | str]:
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
    note: str = "",
) -> dict[str, int | str]:
    """Replace an expense's fields and update its updated_at timestamp."""
    category, subcategory, expense_name = _validate_expense_fields(
        category, subcategory, expense_name
    )
    async with _database() as db:
        cursor = await db.execute(
            """
            UPDATE expense
            SET category = ?, subcategory = ?, expense_name = ?, note = ?,
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
            """,
            (category, subcategory, expense_name, note.strip(), expense_id),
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
