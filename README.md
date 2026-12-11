# Running the server

Run the server over HTTP:

```powershell
uv run fastmcp run .\src\remotemcp\main.py --transport http --host 127.0.0.1 --port 8000
```

To launch it from MCP Inspector over stdio:

```powershell
uv run fastmcp run .\src\remotemcp\main.py --no-banner
```

## Expense management

The server provides async MCP tools for adding, listing, retrieving, updating,
and deleting expenses. Each expense stores `category`, `subcategory`,
`expense_name`, `note`, `created_at`, and `updated_at`; `id` is assigned by
SQLite. Category, subcategory, and expense name are required.

The SQLite database is created as `expenses.db` in the server's working
directory. Set `EXPENSE_DB_PATH` to use a different file.

- `add_expense(category, subcategory, expense_name, note="")`
- `list_expenses(category=None)` optionally filters by exact category
- `get_expense(expense_id)`
- `update_expense(expense_id, category, subcategory, expense_name, note="")`
- `delete_expense(expense_id)`
