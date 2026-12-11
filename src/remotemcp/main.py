from fastmcp import FastMCP
import random
import json


# Create a FastMCP instance
mcp = FastMCP("fastmcp")

#Add two numbers tool
@mcp.tool
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b

@mcp.tool
def random_number(min_value: int, max_value: int=100) -> int:
    """Generate a random number between min_value and max_value."""
    return random.randint(min_value, max_value)

#resource : Server Info
@mcp.resource("info://server")
def server_info() -> str:
    """Return server information."""
    info = {
        "name": "My FastMCP Server",
        "version": "1.0.0",
        "description": "A simple FastMCP server example."
    }
    return json.dumps(info)

# Start the FastMCP server
if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)