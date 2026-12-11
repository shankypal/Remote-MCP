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
`expense_name`, `amount`, `purchase_date`, `note`, `created_at`, and
`updated_at`; `id` is assigned by SQLite. Category, subcategory, expense name,
amount, and purchase date are required. Amount must be greater than zero, and
purchase dates use `YYYY-MM-DD`.

The SQLite database is created in the server user's writable data directory
(`%LOCALAPPDATA%\remotemcp\expenses.db` on Windows or
`$XDG_DATA_HOME/remotemcp/expenses.db` on other platforms, falling back to
`~/.local/share/remotemcp/expenses.db` when unset). Set
`EXPENSE_DB_PATH` in the server process environment to use a different file;
the server creates its parent directory when needed. The server process
account, not the MCP client account, must have write access. Storage errors
include the configured database path.

Existing expense databases are migrated automatically. Older rows retain their
existing information, with `amount` and `purchase_date` left empty until
updated.

- `add_expense(category, subcategory, expense_name, amount, purchase_date, note="")`
- `list_expenses(category=None)` optionally filters by exact category
- `get_expense(expense_id)`
- `update_expense(expense_id, category, subcategory, expense_name, amount, purchase_date, note="")`
- `delete_expense(expense_id)`
