import asyncio
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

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
        database_path = Path(self.temp_dir.name) / "expenses.db"
        database_path_patch = patch("remotemcp.main.DATABASE_PATH", database_path)
        database_path_patch.start()
        self.addCleanup(database_path_patch.stop)

    async def test_expense_crud(self) -> None:
        created = await add_expense("Food", "Groceries", "Weekly shop", "Market")

        self.assertEqual(created["id"], 1)
        self.assertEqual(created["category"], "Food")
        self.assertEqual(created["note"], "Market")
        self.assertEqual(await get_expense(1), created)
        self.assertEqual(await list_expenses("Food"), [created])
        self.assertEqual(await list_expenses("Travel"), [])

        await asyncio.sleep(0.02)
        updated = await update_expense(1, "Home", "Supplies", "Cleaning items")
        self.assertEqual(updated["category"], "Home")
        self.assertEqual(updated["note"], "")
        self.assertEqual(updated["created_at"], created["created_at"])
        self.assertGreater(updated["updated_at"], created["updated_at"])

        self.assertEqual(await delete_expense(1), {"deleted": True, "id": 1})
        self.assertEqual(await list_expenses(), [])
        with self.assertRaisesRegex(ValueError, "was not found"):
            await get_expense(1)

    async def test_required_fields_must_not_be_empty(self) -> None:
        with self.assertRaisesRegex(ValueError, "category must not be empty"):
            await add_expense(" ", "Groceries", "Weekly shop")


if __name__ == "__main__":
    unittest.main()
