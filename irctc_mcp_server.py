"""
Optional MCP server scaffold referenced in the proposal.

This module intentionally keeps runtime dependencies optional so the core app
can run even when MCP packages are not installed.
"""

from __future__ import annotations


try:
    from mcp.server.fastmcp import FastMCP
except Exception:  # pragma: no cover - optional dependency
    FastMCP = None


if FastMCP:
    mcp = FastMCP("irctc-fast")

    @mcp.tool()
    async def start_prewarm(from_station: str, to_station: str, date: str, train_number: str, travel_class: str):
        """Launch the full prewarm pipeline (stub implementation)."""
        return {
            "status": "not_implemented",
            "message": "Wire this tool to BookingOrchestrator.prewarm()",
            "input": {
                "from_station": from_station,
                "to_station": to_station,
                "date": date,
                "train_number": train_number,
                "travel_class": travel_class,
            },
        }

    @mcp.tool()
    async def get_page_state() -> dict:
        """Return current browser page state (stub implementation)."""
        return {
            "status": "not_implemented",
            "message": "Wire this tool to agent/perception snapshot APIs.",
        }

    @mcp.tool()
    async def execute_booking_now() -> dict:
        """Trigger speed-critical execute pipeline (stub implementation)."""
        return {
            "status": "not_implemented",
            "message": "Wire this tool to BookingOrchestrator.execute().",
        }


def main():
    if not FastMCP:
        raise RuntimeError(
            "FastMCP is not installed. Install MCP dependencies to run this server."
        )
    mcp.run()


if __name__ == "__main__":
    main()
