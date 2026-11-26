"""Where things land in the built PDF: pages per section and what goes past a page limit.

Reads the PDF's text with pdftotext (poppler-utils), so it works the same for a
conference paper ("8 pages + references"), a thesis chapter or a one-page CV.
"""

import re
import shutil
import subprocess
from pathlib import Path

from src import get_config

_REFS_HEADING = re.compile(r"^\s*(\d+(\.\d+)*\s+)?(references|bibliography|works cited)\s*$", re.IGNORECASE)


def _norm(text: str) -> str:
    """Lower-case, LaTeX markup dropped, whitespace collapsed: for matching titles in PDF text."""
    text = re.sub(r"\\[a-zA-Z@]+\*?", " ", text)
    text = text.replace("~", " ").replace("\\&", "&")
    text = re.sub(r"[{}\\$]", "", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def page_texts(pdf: Path) -> list[str] | None:
    """Text of each page; None when pdftotext is not installed; ValueError if the PDF is unreadable."""
    tool = shutil.which("pdftotext")
    if tool is None:
        return None
    proc = subprocess.run([tool, "-layout", str(pdf), "-"], capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise ValueError((proc.stderr or "pdftotext failed").strip().splitlines()[-1])
    pages = proc.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


def _lines(page: str) -> list[str]:
    return [l for l in page.splitlines() if l.strip()]


def layout_report(pdf: Path, sections: list[dict], page_limit: int | None = None, exclude_references: bool = False) -> dict:
    """Pages, the page each section starts on, and the overflow past page_limit."""
    try:
        pages = page_texts(pdf)
    except ValueError as exc:
        return {"available": False, "message": f"Could not read the PDF's text: {exc}"}
    if pages is None:
        return {"available": False, "message": "Install poppler-utils (pdftotext) for page layout: sudo apt install poppler-utils"}
    flat = [_norm(p) for p in pages]

    placed, start = [], 0
    for s in sections:
        title = _norm(s["title"])
        page = next((i + 1 for i in range(start, len(flat)) if title and title in flat[i]), None)
        if page is not None:
            start = page - 1
        placed.append({"title": s["title"], "path": s.get("path", ""), "page": page})

    refs_page, refs_at_top = None, False
    for i, page in enumerate(pages):
        lines = _lines(page)
        hit = next((j for j, l in enumerate(lines) if _REFS_HEADING.match(l)), None)
        if hit is not None:
            refs_page, refs_at_top = i + 1, hit <= 1  # allow one running-header line above
            break

    counted = len(pages)
    if exclude_references and refs_page:
        counted = refs_page - 1 if refs_at_top else refs_page
    fills = [len(_lines(p)) for p in pages]
    full = max(fills[:-1] or fills or [1]) or 1
    report = {
        "available": True,
        "pages": len(pages),
        "counted_pages": counted,
        "references_start_page": refs_page,
        "last_page_fill_percent": round(100 * fills[-1] / full) if fills else 0,
        "sections": placed,
    }
    if page_limit:
        over = max(0, counted - page_limit)
        report["page_limit"] = page_limit
        report["within_limit"] = over == 0
        report["over_by_pages"] = over
        if over:
            last_counted = pages[page_limit:counted]
            text = "\n".join(l.strip() for p in last_counted for l in _lines(p))
            cap = get_config("layout")["overflow_chars"]
            report["lines_over"] = sum(len(_lines(p)) for p in last_counted)
            report["overflow_text"] = text[:cap] + ("…" if len(text) > cap else "")
            report["sections_past_limit"] = [s["title"] for s in placed if s["page"] and s["page"] > page_limit]
    return report
