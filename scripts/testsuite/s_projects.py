"""Project tools: create (blank or copy), add an existing one, switch the default."""

import json

import pytest
from fake_overleaf import COOKIE, PROJECT_ID, FakeOverleaf
from mcp.server.mcpserver.exceptions import ToolError

from agent import registry
from integrations.overleaf import web_client
from tools import project_tools


@pytest.fixture
def fake(tmp_path, monkeypatch):
    ov = FakeOverleaf({"main.tex": b"x"})
    monkeypatch.setattr(web_client, "default_transport", ov.transport())
    cfg = tmp_path / "projects.json"
    cfg.write_text(
        json.dumps(
            {
                "default": "master",
                "overleaf_cookie": f"overleaf_session2={COOKIE}",
                "projects": {"master": {"backend": "overleaf-web", "project_id": PROJECT_ID, "main_file": "cv.tex"}},
            }
        )
    )
    monkeypatch.setenv("OVERLEAF_MCP_CONFIG", str(cfg))
    monkeypatch.setenv("OVERLEAF_MCP_HOME", str(tmp_path / "home"))
    for var in ("OVERLEAF_PROJECT_ID", "OVERLEAF_GIT_TOKEN", "OVERLEAF_COOKIE"):
        monkeypatch.delenv(var, raising=False)
    registry.reset()
    ov.cfg = cfg
    return ov


def saved(fake) -> dict:
    return json.loads(fake.cfg.read_text())


def test_copy_from_configured_project(fake):
    r = project_tools.create_project("NeurIPS 2027 Paper", copy_from="master", make_default=True)
    assert r["key"] == "neurips-2027-paper" and r["default"] and r["main_file"] == "cv.tex"
    assert fake.created[-1] == {"id": r["project_id"], "name": "NeurIPS 2027 Paper", "from": PROJECT_ID}
    data = saved(fake)
    assert data["default"] == "neurips-2027-paper" and data["overleaf_cookie"]  # cookie kept
    assert fake.cfg.stat().st_mode & 0o777 == 0o600


def test_blank_project_and_duplicate_key(fake):
    r = project_tools.create_project("Thesis", key="thesis")
    assert r["main_file"] == "main.tex" and not r["default"]
    assert fake.created[-1]["from"] is None
    with pytest.raises(ToolError, match="already configured"):
        project_tools.create_project("Thesis again", key="thesis")


def test_add_existing_and_switch_default(fake):
    fake.created.append({"id": "c" * 24, "name": "Lab Report", "from": None})
    r = project_tools.add_project("lab report", main_file="report.tex")
    assert r["key"] == "lab-report" and r["project_id"] == "c" * 24
    with pytest.raises(ToolError, match="No Overleaf project matches"):
        project_tools.add_project("nothing like this")
    assert project_tools.set_default_project("lab-report") == {"default": "lab-report"}
    assert registry.workspace(None).config.key == "lab-report"
    with pytest.raises(ToolError, match="Unknown project"):
        project_tools.set_default_project("nope")


def test_ambiguous_name_asks_for_id(fake):
    fake.created += [{"id": "a" * 24, "name": "Paper v1", "from": None}, {"id": "b" * 24, "name": "Paper v2", "from": None}]
    with pytest.raises(ToolError, match="Several Overleaf projects match 'paper'"):
        project_tools.add_project("paper")
