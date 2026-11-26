"""LaTeX tools: work by section heading, and compile locally."""

from agent.registry import run


def outline(project: str | None = None, path: str | None = None) -> list[dict]:
    """List section headings with file, level and line span. Default: the main
    file and every file it pulls in with \\input / \\include / \\subfile / \\import,
    in document order. Give `path` to look at one file only."""
    return run(project, lambda ws: ws.outline(path))


def read_section(title: str, project: str | None = None, path: str | None = None) -> dict:
    """Read one section, heading line included, by its title. Searches the main
    file and its included files unless `path` is given."""
    return run(project, lambda ws: ws.read_section(path, title))


def replace_section(title: str, content: str, project: str | None = None, path: str | None = None) -> dict:
    """Replace one whole section (heading line included) with `content`, in
    whichever file holds it. Include the heading command in `content` to keep it."""
    return run(project, lambda ws: ws.replace_section(path, title, content))


def compile(
    project: str | None = None, main_file: str | None = None, engine: str | None = None, where: str = "auto"
) -> dict:
    """Compile and report errors with file and line, plus the PDF path.
    where: local (latexmk/tectonic on this machine, includes unpushed edits),
    overleaf (Overleaf builds what is pushed; overleaf-web projects), auto (local if TeX is installed).
    engine (local only): pdflatex, xelatex or lualatex."""
    return run(project, lambda ws: ws.compile(main_file, engine, where))


def list_documents(project: str | None = None) -> list[dict]:
    """List the project's root documents: every .tex with \\documentclass (e.g. a paper and its
    supplement, a thesis, one CV per application), which one is the main file, and the path of
    each one's latest built PDF."""
    return run(project, lambda ws: ws.documents())


def export_pdf(destination: str, project: str | None = None, main_file: str | None = None) -> dict:
    """Copy a document's latest built PDF to `destination` on this computer: a folder (keeps the
    name, e.g. paper.pdf) or a full .pdf path. Compile first; main_file picks the document."""
    return run(project, lambda ws: ws.export_pdf(destination, main_file))


TOOLS = [
    (outline, "read"),
    (read_section, "read"),
    (replace_section, "write"),
    (compile, "write"),
    (list_documents, "read"),
    (export_pdf, "write"),
]
