"""Project & sync tools: which projects exist, and moving edits to/from Overleaf."""

from mcp.server.mcpserver.exceptions import ToolError

from agent.errors import ConfigError, OverleafMCPError
from agent.registry import run
from integrations.overleaf.web_client import OverleafWebClient
from src import get_config, projects_file
from src.projects import add_project as save_project
from src.projects import load_projects, set_default, shared_cookie, slug


def list_projects() -> dict:
    """List configured projects (no secrets) and which one is the default."""
    try:
        p = load_projects()
    except ConfigError as exc:
        raise ToolError(str(exc)) from exc
    return {
        "default": p.default,
        "config_file": str(projects_file()),
        "projects": [pc.public() for pc in p.items.values()],
    }


def list_overleaf_projects(query: str = "") -> list[dict]:
    """List the projects in the signed-in Overleaf account (needs ./entry.sh login).
    Use add_project to work on one of them. `query` filters by name."""
    try:
        client = _web_client()
        try:
            projects = client.list_projects()
        finally:
            client.close()
    except OverleafMCPError as exc:
        raise ToolError(str(exc)) from exc
    q = query.lower().strip()
    return [p for p in projects if not p["trashed"] and (not q or q in (p["name"] or "").lower())]


def _web_client() -> OverleafWebClient:
    return OverleafWebClient(get_config("overleaf")["web_url"], shared_cookie())


def _find_overleaf_project(client: OverleafWebClient, ref: str) -> dict:
    """An account project by id, exact name, or unique name match."""
    projects = [p for p in client.list_projects() if not p["trashed"]]
    for p in projects:
        if p["id"] == ref:
            return p
    exact = [p for p in projects if (p["name"] or "").lower() == ref.lower()]
    loose = exact or [p for p in projects if ref.lower() in (p["name"] or "").lower()]
    if len(loose) == 1:
        return loose[0]
    if not loose:
        raise ToolError(f"No Overleaf project matches '{ref}'. Use list_overleaf_projects to see them.")
    names = "; ".join(f"{p['name']} [{p['id']}]" for p in loose[:8])
    raise ToolError(f"Several Overleaf projects match '{ref}': {names}. Pass the id instead.")


def create_project(
    name: str, copy_from: str | None = None, key: str | None = None, main_file: str | None = None, make_default: bool = False
) -> dict:
    """Create a new Overleaf project and start working on it here: blank, or a copy of a
    template / earlier project (copy_from: a configured project key, an Overleaf project id,
    or its name). key is the short name used in other tools (default: from the name).
    main_file defaults to the copied project's main file, else main.tex."""
    try:
        configured = load_projects().items
        client = _web_client()
        try:
            if copy_from:
                source = configured.get(copy_from)
                source_id = source.project_id if source and source.project_id else _find_overleaf_project(client, copy_from)["id"]
                new_id = client.clone_project(source_id, name)
                main = main_file or (source.main_file if source else "main.tex")
            else:
                new_id = client.create_project(name)
                main = main_file or "main.tex"
        finally:
            client.close()
        entry = {"name": name, "backend": "overleaf-web", "project_id": new_id, "main_file": main}
        result = save_project(key or slug(name), entry, make_default)
    except OverleafMCPError as exc:
        raise ToolError(str(exc)) from exc
    return {**result, "created": "copy of " + copy_from if copy_from else "blank project"}


def add_project(project: str, key: str | None = None, main_file: str = "main.tex", make_default: bool = False) -> dict:
    """Start working on an existing Overleaf project: `project` is its id or name (see
    list_overleaf_projects). Adds it to projects.json; key is the short name for other tools."""
    try:
        client = _web_client()
        try:
            found = _find_overleaf_project(client, project)
        finally:
            client.close()
        entry = {"name": found["name"], "backend": "overleaf-web", "project_id": found["id"], "main_file": main_file}
        return save_project(key or slug(found["name"]), entry, make_default)
    except OverleafMCPError as exc:
        raise ToolError(str(exc)) from exc


def set_default_project(key: str) -> dict:
    """Make a configured project the default, used when `project` is left out."""
    try:
        return set_default(key)
    except OverleafMCPError as exc:
        raise ToolError(str(exc)) from exc


def pull(project: str | None = None) -> dict:
    """Fetch the latest version from Overleaf into the local working copy.
    Local edits are kept; if they clash with remote changes nothing is changed."""
    return run(project, lambda ws: ws.backend.pull().as_dict())


def status(project: str | None = None) -> dict:
    """Show local edits not yet pushed to Overleaf."""
    return run(project, lambda ws: {**ws.config.public(), **ws.backend.status()})


def diff(project: str | None = None, path: str | None = None) -> str:
    """Unified diff of everything that `push` would send (optionally one file)."""
    return run(project, lambda ws: ws.backend.diff(path) or "No local changes.")


def push(message: str, project: str | None = None) -> dict:
    """Publish local edits to Overleaf as one commit. Refuses, without
    overwriting, if someone changed the same lines on Overleaf meanwhile.
    Show the user the diff and get confirmation before calling this."""
    return run(project, lambda ws: ws.backend.push(message).as_dict())


def discard_changes(project: str | None = None, paths: list[str] | None = None) -> dict:
    """Throw away local edits not yet pushed (all, or only `paths`)."""
    return run(project, lambda ws: ws.backend.discard(paths).as_dict())


# (function, effect) — effect picks the MCP annotation in tools/registry.py
TOOLS = [
    (list_projects, "read"),
    (list_overleaf_projects, "remote_read"),
    (create_project, "remote"),
    (add_project, "write"),
    (set_default_project, "write"),
    (pull, "remote"),
    (status, "read"),
    (diff, "read"),
    (push, "remote"),
    (discard_changes, "destructive"),
]
