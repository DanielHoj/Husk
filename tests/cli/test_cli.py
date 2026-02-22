"""Tests for the CLI commands."""

import json
import os
import tempfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from ideaflow.cli.app import app, _reset_store

runner = CliRunner()


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        os.environ["IDEAFLOW_DB"] = str(db_path)
        yield db_path
        _reset_store()
        if "IDEAFLOW_DB" in os.environ:
            del os.environ["IDEAFLOW_DB"]


def test_add_idea(temp_db):
    """Test adding an idea via CLI."""
    result = runner.invoke(app, ["add", "Test idea"])
    assert result.exit_code == 0
    assert "Test idea" in result.stdout


def test_add_with_tags(temp_db):
    """Test adding an idea with tags."""
    result = runner.invoke(app, ["add", "Tagged idea", "--tag", "python", "--tag", "ml"])
    assert result.exit_code == 0
    assert "Tagged idea" in result.stdout
    assert "python" in result.stdout
    assert "ml" in result.stdout


def test_list_ideas(temp_db):
    """Test listing all ideas."""
    # Add some ideas
    runner.invoke(app, ["add", "First idea"])
    runner.invoke(app, ["add", "Second idea"])

    # List them
    result = runner.invoke(app, ["list"])
    assert result.exit_code == 0
    assert "First idea" in result.stdout
    assert "Second idea" in result.stdout


def test_list_with_tag_filter(temp_db):
    """Test filtering ideas by tag."""
    # Add ideas with different tags
    runner.invoke(app, ["add", "Python idea", "--tag", "python"])
    runner.invoke(app, ["add", "Rust idea", "--tag", "rust"])

    # Filter by tag
    result = runner.invoke(app, ["list", "--tag", "python"])
    assert result.exit_code == 0
    assert "Python idea" in result.stdout
    assert "Rust idea" not in result.stdout


def test_show_idea(temp_db):
    """Test showing idea details."""
    # Add an idea and get its ID
    add_result = runner.invoke(app, ["add", "Detailed idea", "--json"])
    assert add_result.exit_code == 0
    idea_data = json.loads(add_result.stdout)
    idea_id = idea_data["id"]

    # Show the idea using ID prefix
    prefix = idea_id[:8]
    result = runner.invoke(app, ["show", prefix])
    assert result.exit_code == 0
    assert "Detailed idea" in result.stdout
    assert idea_id in result.stdout


def test_json_output(temp_db):
    """Test JSON output format."""
    result = runner.invoke(app, ["add", "JSON test", "--json"])
    assert result.exit_code == 0

    # Parse the JSON output
    data = json.loads(result.stdout)
    assert data["title"] == "JSON test"
    assert "id" in data
    assert "created_at" in data


def test_search(temp_db):
    """Test semantic search."""
    # Add some ideas
    runner.invoke(app, ["add", "Python machine learning tutorial"])
    runner.invoke(app, ["add", "Pasta cooking recipe"])

    # Search for ML-related content
    result = runner.invoke(app, ["search", "machine learning python"])
    assert result.exit_code == 0
    assert "Python machine learning tutorial" in result.stdout
    # Cooking recipe should not be the top result
    lines = result.stdout.strip().split("\n")
    # The ML tutorial should appear before the cooking recipe
    ml_line = next((i for i, line in enumerate(lines) if "machine learning" in line.lower()), None)
    cooking_line = next((i for i, line in enumerate(lines) if "cooking" in line.lower()), None)
    if ml_line is not None and cooking_line is not None:
        assert ml_line < cooking_line, "ML tutorial should rank higher than cooking"
