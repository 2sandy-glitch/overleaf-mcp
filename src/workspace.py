"""File operations on a project's local working copy.

Backend-agnostic: whatever backend syncs the folder, reading and editing work
the same. Every path is checked to stay inside the working copy and away from
.git, so a tool call can never touch files elsewhere on the machine.
"""

import fnmatch
import re
import shutil
import threading
from pathlib import Path

from agent.errors import WorkspaceError
from integrations import Backend, build_backend
from latex import checks
from latex import sections as sec
from latex import wordcount
from latex.compile import available_compiler, compile_project
from latex.includes import document_sections, include_tree
from latex.pdf_layout import layout_report
from src import data_dir, get_config
from src.projects import ProjectConfig

_DOCCLASS = re.compile(r"^\s*\\documentclass", re.MULTILINE)
_COMMENT = re.compile(r"(?<!\\)%.*")


def _strip_comments(text: str) -> str:
    return _COMMENT.sub("", text)


class Workspace:
    def __init__(self, pc: ProjectConfig):
        self.config = pc
        self.backend: Backend = build_backend(pc)
        self.lock = threading.RLock()
        self._ready = False

    @property
    def root(self) -> Path:
        return self.backend.workdir

    def ready(self) -> None:
        if not self._ready:
            self.backend.ensure_ready()
            self._ready = True

    # ---- path safety ----------------------------------------------------

    def resolve(self, rel: str, must_exist: bool = True) -> Path:
        if not rel or rel.startswith("/") or rel.startswith("~"):
            raise WorkspaceError(f"Use a path relative to the project root, got '{rel}'.")
        root = self.root.resolve()
        target = (root / rel).resolve()
        if root != target and root not in target.parents:
            raise WorkspaceError(f"Path '{rel}' leaves the project folder.")
        if ".git" in target.relative_to(root).parts:
            raise WorkspaceError("The .git folder is off limits.")
        if must_exist and not target.exists():
            raise WorkspaceError(f"'{rel}' does not exist in the project.")
        return target

    def rel(self, path: Path) -> str:
        return path.resolve().relative_to(self.root.resolve()).as_posix()

    # ---- reading --------------------------------------------------------

    def list_files(self, pattern: str = "*") -> list[dict]:
        self.ready()
        out = []
        for p in sorted(self.root.rglob("*")):
            if not p.is_file() or ".git" in p.relative_to(self.root).parts:
                continue
            rel = self.rel(p)
            if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(p.name, pattern):
                out.append({"path": rel, "bytes": p.stat().st_size})
        return out

    def read(self, rel: str, start_line: int | None = None, end_line: int | None = None) -> str:
        self.ready()
        path = self.resolve(rel)
        if path.is_dir():
            raise WorkspaceError(f"'{rel}' is a folder.")
        if path.stat().st_size > get_config("files")["max_read_bytes"]:
            raise WorkspaceError(f"'{rel}' is too large to read as text.")
        data = path.read_bytes()
        if b"\x00" in data[:4096]:
            raise WorkspaceError(f"'{rel}' is a binary file.")
        text = data.decode("utf-8", errors="replace")
        if start_line or end_line:
            lines = text.splitlines()
            s = max(1, start_line or 1)
            e = min(len(lines), end_line or len(lines))
            return "\n".join(f"{n:>5}  {lines[n - 1]}" for n in range(s, e + 1))
        return text

    def search(self, query: str, regex: bool = False, pattern: str = "*.tex") -> list[dict]:
        self.ready()
        max_hits = get_config("search")["max_hits"]
        text_suffixes = set(get_config("files")["text_suffixes"])
        try:
            rx = re.compile(query if regex else re.escape(query), re.IGNORECASE)
        except re.error as exc:
            raise WorkspaceError(f"Bad regex: {exc}") from exc
        hits = []
        for f in self.list_files(pattern):
            path = self.root / f["path"]
            if path.suffix not in text_suffixes:
                continue
            for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                if rx.search(line):
                    hits.append({"path": f["path"], "line": n, "text": line.strip()[:300]})
                    if len(hits) >= max_hits:
                        return hits
        return hits

    # ---- writing --------------------------------------------------------

    def write(self, rel: str, content: str) -> dict:
        self.ready()
        path = self.resolve(rel, must_exist=False)
        existed = path.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return {"path": rel, "created": not existed, "bytes": len(content.encode())}

    def edit(self, rel: str, old: str, new: str, replace_all: bool = False) -> dict:
        self.ready()
        text = self.read(rel)
        count = text.count(old)
        if count == 0:
            raise WorkspaceError(f"Text to replace was not found in '{rel}'. Re-read the file; it may have changed.")
        if count > 1 and not replace_all:
            raise WorkspaceError(
                f"Text to replace appears {count} times in '{rel}'. Include more surrounding text, or set replace_all."
            )
        self.resolve(rel).write_text(text.replace(old, new) if replace_all else text.replace(old, new, 1))
        return {"path": rel, "replacements": count if replace_all else 1}

    def delete(self, rel: str) -> dict:
        self.ready()
        path = self.resolve(rel)
        if path == self.root.resolve():
            raise WorkspaceError("Refusing to delete the project root.")
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        return {"deleted": rel}

    def move(self, src: str, dst: str) -> dict:
        self.ready()
        s = self.resolve(src)
        d = self.resolve(dst, must_exist=False)
        if d.exists():
            raise WorkspaceError(f"'{dst}' already exists.")
        d.parent.mkdir(parents=True, exist_ok=True)
        s.rename(d)
        return {"from": src, "to": dst}

    def import_file(self, source: str, dest: str) -> dict:
        self.ready()
        src = Path(source).expanduser()
        if not src.is_file():
            raise WorkspaceError(f"Local file '{source}' not found.")
        d = self.resolve(dest, must_exist=False)
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, d)
        return {"path": dest, "bytes": d.stat().st_size}

    # ---- sections -------------------------------------------------------

    def _maybe_text(self, rel: str) -> str | None:
        """Text of a .tex file in the project, or None if it is missing / not usable."""
        try:
            path = self.resolve(rel)
        except WorkspaceError:
            return None
        if not path.is_file() or path.suffix != ".tex":
            return None
        try:
            return self.read(rel)
        except WorkspaceError:
            return None

    def document_files(self, rel: str | None = None) -> list[str]:
        """The given file (or the main file) plus everything it \\input/\\include-s, in order."""
        self.ready()
        root = rel or self.config.main_file
        if rel:
            self.resolve(rel)
        files = include_tree(root, self._maybe_text)
        if not files:
            raise WorkspaceError(f"'{root}' not found or not a .tex file. Set main_file for this project or pass path.")
        return files

    def _all_sections(self, rel: str | None) -> list:
        root = rel or self.config.main_file
        self.document_files(rel)  # validates root
        found = document_sections(root, self._maybe_text, self.config.section_commands)
        # With an explicit path, only that file's own sections (still trimmed at its includes).
        return [s for s in found if s.path == rel] if rel else found

    def _find(self, rel: str | None, title: str):
        try:
            return sec.find_section(self._all_sections(rel), title)
        except ValueError as exc:
            raise WorkspaceError(str(exc)) from exc

    def outline(self, rel: str | None = None) -> list[dict]:
        return [s.as_dict() for s in self._all_sections(rel)]

    def read_section(self, rel: str | None, title: str) -> dict:
        s = self._find(rel, title)
        return {**s.as_dict(), "content": sec.section_text(self.read(s.path), s)}

    def replace_section(self, rel: str | None, title: str, content: str) -> dict:
        s = self._find(rel, title)
        text = self.read(s.path)
        self.resolve(s.path).write_text(sec.replace_section(text, s, content))
        return {"path": s.path, "replaced": s.title, "old_lines": [s.start_line, s.end_line]}

    # ---- compile --------------------------------------------------------

    def compile(
        self,
        main_file: str | None = None,
        engine: str | None = None,
        where: str = "auto",
        page_limit: int | None = None,
        exclude_references: bool = False,
    ) -> dict:
        """Build, then (with page_limit) report where sections land and what goes past the limit."""
        result = self._build(main_file, engine, where)
        if page_limit and result.get("pdf"):
            result["layout"] = self._layout(result.get("main_file") or main_file, Path(result["pdf"]), page_limit, exclude_references)
        return result

    def page_layout(self, main_file: str | None = None, page_limit: int | None = None, exclude_references: bool = False) -> dict:
        """Layout of a document's latest PDF without compiling again."""
        main = main_file or self.config.main_file
        pdf = self.latest_pdf(main)
        if pdf is None:
            raise WorkspaceError(f"No PDF built yet for '{main}'. Run compile first.")
        return {"document": main, "pdf": str(pdf), **self._layout(main, pdf, page_limit, exclude_references)}

    def sections_of(self, main_file: str) -> list:
        """Sections of a document: its root file and everything it includes."""
        return document_sections(main_file, self._maybe_text, self.config.section_commands)

    def _layout(self, main: str, pdf: Path, page_limit: int | None, exclude_references: bool) -> dict:
        sections = [s.as_dict() for s in self.sections_of(main)] if self._maybe_text(main) else []
        return layout_report(pdf, sections, page_limit, exclude_references)

    def _build(self, main_file: str | None, engine: str | None, where: str) -> dict:
        self.ready()
        main = main_file or self.config.main_file
        self.resolve(main)
        can_remote = self.backend.can_remote_compile
        if where == "auto":
            where = "local" if available_compiler() or not can_remote else "overleaf"
        if where == "overleaf":
            if not can_remote:
                raise WorkspaceError(
                    "Compiling on Overleaf needs an overleaf-web project, or an overleaf-git project with a "
                    "session cookie (run ./entry.sh login)."
                )
            return self.backend.remote_compile(main, self.build_dir("overleaf"))
        if where != "local":
            raise WorkspaceError("where must be auto, local or overleaf.")
        engine = engine or get_config("compile")["default_engine"]
        return compile_project(self.root, main, self.build_dir("local"), engine)

    # ---- source checks ----------------------------------------------------

    def _document_texts(self, main_file: str | None) -> tuple[str, dict[str, str]]:
        main = main_file or self.config.main_file
        files = self.document_files(main)
        return main, {f: self.read(f) for f in files}

    def check_citations(self, main_file: str | None = None) -> dict:
        main, files = self._document_texts(main_file)
        main_dir = str(Path(main).parent)
        bibs = {}
        for b in checks.bib_files(files, "" if main_dir == "." else main_dir):
            try:
                bibs[b] = self.read(b)
            except WorkspaceError:
                bibs[b] = None
        return {"document": main, **checks.check_citations(files, bibs)}

    def check_references(self, main_file: str | None = None) -> dict:
        main, files = self._document_texts(main_file)
        return {"document": main, **checks.check_references(files)}

    def word_count(self, main_file: str | None = None) -> dict:
        """Words in a document: total, abstract, and per section (including its subsections)."""
        main, files = self._document_texts(main_file)
        bodies = {f: (wordcount.body_of(t) if f == main else t) for f, t in files.items()}
        abstract = next((n for t in bodies.values() if (n := wordcount.abstract_words(t)) is not None), None)
        sections = []
        for s in self.sections_of(main):
            lines = files[s.path].splitlines()[s.start_line : s.end_line]  # body after the heading line
            sections.append({"title": s.title, "path": s.path, "level": s.level, "words": wordcount.count_words("\n".join(lines))})
        return {
            "document": main,
            "total": sum(wordcount.count_words(t) for t in bodies.values()),
            "abstract": abstract,
            "sections": sections,
            "note": "Section counts include their subsections; commands, math, citations and labels are not counted.",
        }

    # ---- documents & outputs ----------------------------------------------

    def build_dir(self, where: str) -> Path:
        return data_dir() / "builds" / self.config.key / where

    def documents(self) -> list[dict]:
        """Root documents: .tex files with \\documentclass (a paper, its supplement, one CV per job...)."""
        self.ready()
        out = []
        for f in self.list_files("*.tex"):
            text = self._maybe_text(f["path"]) or ""
            if _DOCCLASS.search(_strip_comments(text)):
                pdf = self.latest_pdf(f["path"])
                out.append(
                    {
                        "path": f["path"],
                        "main": f["path"] == self.config.main_file,
                        "last_pdf": str(pdf) if pdf else None,
                    }
                )
        return out

    def latest_pdf(self, main_file: str | None = None) -> Path | None:
        """The newest PDF built for a document, from an Overleaf or a local compile."""
        stem = Path(main_file or self.config.main_file).stem
        found = [p for p in (self.build_dir("overleaf") / f"{stem}.pdf", self.build_dir("local") / f"{stem}.pdf") if p.exists()]
        return max(found, key=lambda p: p.stat().st_mtime) if found else None

    def export_pdf(self, destination: str, main_file: str | None = None) -> dict:
        """Copy a document's latest PDF to a folder or file path on this computer."""
        main = main_file or self.config.main_file
        pdf = self.latest_pdf(main)
        if pdf is None:
            raise WorkspaceError(f"No PDF built yet for '{main}'. Run compile first.")
        dest = Path(destination).expanduser()
        if not dest.is_absolute():
            raise WorkspaceError("Give an absolute destination path, e.g. ~/Downloads or /home/me/papers/final.pdf.")
        if dest.is_dir() or destination.endswith("/"):
            dest = dest / pdf.name
        elif dest.suffix.lower() != ".pdf":
            dest = dest.with_suffix(".pdf")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pdf, dest)
        return {"document": main, "pdf": str(dest), "bytes": dest.stat().st_size, "built": pdf.stat().st_mtime}
