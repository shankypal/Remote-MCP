import asyncio
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

import aiosqlite
from remotemcp.main import (
    add_expense,
    delete_expense,
    get_expense,
    list_expenses,
    update_expense,
)


class ExpenseToolsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.database_path = Path(self.temp_dir.name) / "data" / "expenses.db"
        database_path_patch = patch(
            "remotemcp.main.DATABASE_PATH", self.database_path
        )
        database_path_patch.start()
        self.addCleanup(database_path_patch.stop)

    async def test_expense_crud(self) -> None:
        created = await add_expense(
            "Food", "Groceries", "Weekly shop", 12.5, "2026-12-10", "Market"
        )

        self.assertEqual(created["id"], 1)
        self.assertEqual(created["category"], "Food")
        self.assertEqual(created["amount"], 12.5)
        self.assertEqual(created["purchase_date"], "2026-12-10")
        self.assertEqual(created["note"], "Market")
        self.assertEqual(await get_expense(1), created)
        self.assertEqual(await list_expenses("Food"), [created])
        self.assertEqual(await list_expenses("Travel"), [])

        await asyncio.sleep(0.02)
        updated = await update_expense(
            1, "Home", "Supplies", "Cleaning items", 20.25, "2026-12-11"
        )
        self.assertEqual(updated["category"], "Home")
        self.assertEqual(updated["amount"], 20.25)
        self.assertEqual(updated["purchase_date"], "2026-12-11")
        self.assertEqual(updated["note"], "")
        self.assertEqual(updated["created_at"], created["created_at"])
        self.assertGreater(updated["updated_at"], created["updated_at"])

        self.assertEqual(await delete_expense(1), {"deleted": True, "id": 1})
        self.assertEqual(await list_expenses(), [])
        with self.assertRaisesRegex(ValueError, "was not found"):
            await get_expense(1)

    async def test_required_fields_must_not_be_empty(self) -> None:
        with self.assertRaisesRegex(ValueError, "category must not be empty"):
            await add_expense(" ", "Groceries", "Weekly shop", 12.5, "2026-12-10")

    async def test_amount_and_purchase_date_are_validated(self) -> None:
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            await add_expense("Food", "Groceries", "Weekly shop", 0, "2026-12-10")
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            await add_expense("Food", "Groceries", "Weekly shop", 12.5, "not-a-date")

    async def test_existing_database_is_migrated(self) -> None:
        self.database_path.parent.mkdir(parents=True)
        async with aiosqlite.connect(self.database_path) as db:
            await db.execute(
                """
                CREATE TABLE expense (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    subcategory TEXT NOT NULL,
                    expense_name TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            await db.execute(
                "INSERT INTO expense "
                "(category, subcategory, expense_name, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                ("Food", "Groceries", "Old record", "2026-01-01", "2026-01-01"),
            )
            await db.commit()

        migrated = await get_expense(1)
        self.assertIsNone(migrated["amount"])
        self.assertIsNone(migrated["purchase_date"])
        self.assertEqual(migrated["expense_name"], "Old record")

    async def test_write_permission_error_identifies_database_path(self) -> None:
        with patch(
            "remotemcp.main.asyncio.to_thread",
            new=AsyncMock(side_effect=PermissionError("denied")),
        ):
            with self.assertRaisesRegex(PermissionError, "EXPENSE_DB_PATH"):
                await list_expenses()


if __name__ == "__main__":
    unittest.main()
