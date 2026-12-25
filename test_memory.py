"""Run with python -B test_memory.py. All writes use a disposable database."""
import asyncio
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


def client(path, *extra):
    script = Path(__file__).with_name("ssq_memory_mcp.py").resolve()
    return Client(StdioTransport(sys.executable, ["-B", str(script), "--project", "demo",
                                                  "--db", str(path), *extra]))


async def test(path):
    read = "read_project_memory"
    save = "save_project_decision"
    scope = {"project": "demo"}
    entry = dict(scope, topic="build", decision="Use Python.", expected_revision=0)
    async with client(path) as c:
        assert (await c.call_tool(read, scope)).data["decisions"] == []
        assert not path.exists()
        assert (await c.call_tool(read, {"project": "other"}, raise_on_error=False)).is_error
        for change in [dict(project="other"), dict(topic="../bad"), dict(decision="   "),
                       dict(topic="registration-standard"), dict(expected_revision=-1),
                       dict(decision="x" * 2001), dict(decision="a@example.org"),
                       dict(decision="api_key=example"), dict(decision="User: hello")]:
            assert (await c.call_tool(save, entry | change, raise_on_error=False)).is_error
        assert not path.exists()
        assert (await c.call_tool(save, entry)).data == {"saved": True, "revision": 1}
        assert (await c.call_tool(save, entry)).data == {"saved": False, "revision": 1}
        results = await asyncio.gather(*(c.call_tool(save, dict(entry, decision=value,
            expected_revision=1), raise_on_error=False) for value in ["Use A.", "Use B."]))
        assert sum(r.is_error for r in results) == 1
        assert (await c.call_tool(save, entry, raise_on_error=False)).is_error
    async with client(path, "--read-only") as c:
        assert [t.name for t in await c.list_tools()] == [read]
        assert [r["revision"] for r in (await c.call_tool(read, scope)).data["decisions"]] == [2]
        records = (await c.call_tool(read, dict(scope, history=True))).data["decisions"]
        assert [r["revision"] for r in records] == [1, 2]


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        asyncio.run(test(Path(folder) / "test memory.sqlite3"))
    print("MCP stdio checks passed")
