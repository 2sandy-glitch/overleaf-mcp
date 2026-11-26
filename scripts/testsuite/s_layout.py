"""Page layout from the built PDF: section pages, page limits, references, overflow."""

import shutil

import pytest
from pdf_fixture import make_pdf

from latex.compile import page_count
from latex.pdf_layout import layout_report

pytestmark = pytest.mark.skipif(shutil.which("pdftotext") is None, reason="pdftotext (poppler-utils) not installed")

SECTIONS = [{"title": t, "path": "main.tex"} for t in ("Introduction", "Related Work", "Method", "Results \\& Discussion")]


@pytest.fixture
def paper(tmp_path):
    return make_pdf(
        tmp_path / "paper.pdf",
        [
            ["A Paper Title", "1 Introduction", "We study things.", "2 Related Work", "Prior art."],
            ["3 Method", "Our method.", "More method."],
            ["4 Results & Discussion", "It works."],
            ["References", "[1] Someone. A book. 2020."],
        ],
    )


def test_sections_found_on_their_pages(paper):
    r = layout_report(paper, SECTIONS)
    assert r["pages"] == 4 and page_count("", paper) == 4
    assert [(s["title"], s["page"]) for s in r["sections"]] == [
        ("Introduction", 1),
        ("Related Work", 1),
        ("Method", 2),
        ("Results \\& Discussion", 3),  # LaTeX markup ignored when matching
    ]
    assert r["references_start_page"] == 4


def test_page_limit_with_references_excluded(paper):
    r = layout_report(paper, SECTIONS, page_limit=3, exclude_references=True)
    assert r["counted_pages"] == 3 and r["within_limit"]

    r = layout_report(paper, SECTIONS, page_limit=3)
    assert not r["within_limit"] and r["over_by_pages"] == 1
    assert r["overflow_text"].startswith("References")


def test_overflow_tells_what_to_cut(tmp_path):
    cv = make_pdf(
        tmp_path / "cv.pdf",
        [["Summary", "Engineer.", "Experience", "Acme, 2024"] + ["bullet"] * 40, ["Education", "B.Tech, 2026"]],
    )
    sections = [{"title": t} for t in ("Summary", "Experience", "Education")]
    r = layout_report(cv, sections, page_limit=1)
    assert r["over_by_pages"] == 1 and r["lines_over"] == 2
    assert r["sections_past_limit"] == ["Education"]
    assert "B.Tech" in r["overflow_text"]
    assert r["last_page_fill_percent"] < 10


def test_missing_section_is_reported_not_guessed(paper):
    r = layout_report(paper, [{"title": "Appendix"}])
    assert r["sections"] == [{"title": "Appendix", "path": "", "page": None}]


def test_unreadable_pdf_is_explained(tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"%PDF-1.5 not really")
    r = layout_report(bad, SECTIONS, page_limit=1)
    assert r["available"] is False and "Could not read" in r["message"]
