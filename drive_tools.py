"""Drive the MCP server through its stdio transport and save the audit output."""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / ".vendor"))
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    root = Path(__file__).parent
    env = dict(os.environ, PYTHONPATH=str(root / ".vendor"))
    params = StdioServerParameters(command=sys.executable, args=[str(root / "main.py")], cwd=str(root), env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            output = []
            for tool, args in (("data_quality_report", {}), ("weekly_verdicts", {}), ("route_evidence", {"route": "R-14"}), ("route_evidence", {"route": "R-35"}), ("route_evidence", {"route": "R-33"})):
                result = await session.call_tool(tool, args)
                output.append({"tool": tool, "arguments": args, "result": result.model_dump(mode="json")})
    (root / "tool_run.json").write_text(__import__("json").dumps(output, indent=2), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
