"""Spike: a single "hello" tool served over stdio.

Used to learn how MCP clients register a local server, where its logs go, and how tool errors reach the AI.
It is throwaway code and will be replaced by the real package in the skeleton milestone.
"""

import logging
import sys

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

# With stdio, stdout carries the protocol itself, so all logging must go to stderr.
logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("hello_spike")

mcp = MCPServer("personal-mcp-spike", instructions="A test server with one greeting tool.")


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def hello(name: str) -> str:
    """Greet someone by name.

    Pass a blank name to see an error the AI can act on, or "crash" to see an unexpected failure.
    """
    logger.info("hello called with name=%r", name)

    # An expected, fixable problem: the AI gets this exact message and can retry.
    if not name.strip():
        raise ToolError("name must not be blank. Pass a person's name, such as 'Ada'.")

    # An unexpected failure: the AI only sees a generic error, the details stay in the server log.
    if name.strip().lower() == "crash":
        raise RuntimeError("simulated internal failure")

    return f"Hello, {name.strip()}!"


if __name__ == "__main__":
    mcp.run()
