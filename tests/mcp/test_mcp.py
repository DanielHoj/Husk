# tests/mcp/test_mcp.py
import json

import pytest
import pytest_asyncio

from mcp import ClientSession, types
from mcp.client.stdio import stdio_client, StdioServerParameters


# These tests are integration tests that spin up the MCP server as a subprocess.
# They're slower but test the real stdio transport.


@pytest.fixture
def server_params():
    return StdioServerParameters(
        command="uv",
        args=["run", "idea", "mcp"],
        env={"IDEAFLOW_DB": "/tmp/test_mcp_ideaflow.db"},
    )


@pytest.mark.asyncio
async def test_mcp_list_tools(server_params):
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool_names = [t.name for t in tools.tools]
            assert "idea_add" in tool_names
            assert "idea_search" in tool_names
            assert "idea_list" in tool_names
            assert "idea_show" in tool_names
            assert "idea_edit" in tool_names
            assert "idea_link" in tool_names
            assert "idea_todo" in tool_names
            assert "idea_graph" in tool_names


@pytest.mark.asyncio
async def test_mcp_add_and_list(server_params):
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # Add an idea
            result = await session.call_tool("idea_add", {
                "title": "MCP test idea",
                "tags": ["test"],
            })
            content = result.content[0]
            assert isinstance(content, types.TextContent)
            data = json.loads(content.text)
            assert data["title"] == "MCP test idea"
            idea_id = data["id"]

            # List ideas
            result = await session.call_tool("idea_list", {})
            content = result.content[0]
            data = json.loads(content.text)
            assert any(i["title"] == "MCP test idea" for i in data)

            # Show idea
            result = await session.call_tool("idea_show", {"id": idea_id})
            content = result.content[0]
            data = json.loads(content.text)
            assert data["title"] == "MCP test idea"


@pytest.mark.asyncio
async def test_mcp_todo_workflow(server_params):
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            result = await session.call_tool("idea_add", {"title": "Todo via MCP"})
            idea_id = json.loads(result.content[0].text)["id"]

            await session.call_tool("idea_todo", {"id": idea_id, "status": "pending"})
            result = await session.call_tool("idea_show", {"id": idea_id})
            assert json.loads(result.content[0].text)["status"] == "pending"


@pytest.mark.asyncio
async def test_mcp_list_resources(server_params):
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            resources = await session.list_resources()
            uris = [str(r.uri) for r in resources.resources]
            assert "idea://recent" in uris
            assert "idea://todos" in uris
