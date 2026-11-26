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
    project: str | None = None,
    main_file: str | None = None,
    engine: str | None = None,
    where: str = "auto",
    page_limit: int | None = None,
    exclude_references: bool = False,
) -> dict:
    """Compile a document and report errors with file and line, the PDF path and its pages.
    main_file picks the document (default: the project's main file).
    where: local (latexmk/tectonic on this machine, includes unpushed edits),
    overleaf (Overleaf builds what is pushed), auto (local if TeX is installed).
    page_limit: also report the page each section starts on and exactly what goes past the
    limit (e.g. 8 for a conference paper, 1 for a one-page CV); exclude_references=True
    stops counting at the References heading. engine (local only): pdflatex, xelatex, lualatex."""
    return run(project, lambda ws: ws.compile(main_file, engine, where, page_limit, exclude_references))


def page_layout(
    project: str | None = None, main_file: str | None = None, page_limit: int | None = None, exclude_references: bool = False
) -> dict:
    """Where each section lands in a document's latest PDF, how full the last page is and,
    with page_limit, the text that goes past the limit. Does not compile again."""
    return run(project, lambda ws: ws.page_layout(main_file, page_limit, exclude_references))


def list_documents(project: str | None = None) -> list[dict]:
    """List the project's root documents: every .tex with \\documentclass (e.g. a paper and its
    supplement, a thesis, one CV per application), which one is the main file, and the path of
    each one's latest built PDF."""
    return run(project, lambda ws: ws.documents())


def export_pdf(destination: str, project: str | None = None, main_file: str | None = None) -> dict:
    """Copy a document's latest built PDF to `destination` on this computer: a folder (keeps the
    name, e.g. paper.pdf) or a full .pdf path. Compile first; main_file picks the document."""
    return run(project, lambda ws: ws.export_pdf(destination, main_file))


def check_citations(project: str | None = None, main_file: str | None = None) -> dict:
    """Check every \\cite in a document (and the files it includes) against its .bib files or
    \\bibitem list, without compiling: undefined keys with path:line, duplicate keys, unused
    entries, entries missing fields their type needs, and .bib files that are named but missing."""
    return run(project, lambda ws: ws.check_citations(main_file))


def check_references(project: str | None = None, main_file: str | None = None) -> dict:
    """Check every \\ref / \\eqref / \\cref / \\autoref... against the \\label-s, without compiling:
    undefined references with path:line, labels defined twice, and labels never referenced."""
    return run(project, lambda ws: ws.check_references(main_file))


def word_count(project: str | None = None, main_file: str | None = None) -> dict:
    """Count words in a document and the files it includes, ignoring LaTeX commands, math,
    citations, labels and comments: the total, the abstract on its own, and each section
    (a section's count includes its subsections). For abstract and section word limits."""
    return run(project, lambda ws: ws.word_count(main_file))


TOOLS = [
    (outline, "read"),
    (read_section, "read"),
    (replace_section, "write"),
    (compile, "write"),
    (page_layout, "read"),
    (word_count, "read"),
    (check_citations, "read"),
    (check_references, "read"),
    (list_documents, "read"),
    (export_pdf, "write"),
]
