# Running the server

Run the server over HTTP:

```powershell
uv run fastmcp run .\src\remotemcp\main.py --transport http --host 127.0.0.1 --port 8000
```

To launch it from MCP Inspector over stdio:

```powershell
uv run fastmcp run .\src\remotemcp\main.py --no-banner
```