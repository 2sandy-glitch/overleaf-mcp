"""LaTeX-aware word counts."""

import json

import pytest

from agent import registry
from latex.wordcount import abstract_words, count_words

MAIN = r"""\documentclass{article}
\usepackage{amsmath} % preamble words never count
\title{Ignored Title Words}
\begin{document}
\begin{abstract}
We count words, not \textbf{commands}.
\end{abstract}
\section{Intro}\label{sec:intro}
This has $x^2 + y$ math and a citation \cite{a, b} and~a \ref{sec:intro} reference. % comment words
\subsection{Detail}
It's well-known that \emph{emphasis} counts.
\begin{equation} E = mc^2 \end{equation}
\input{more}
\end{document}
"""


@pytest.fixture
def ws(tmp_path, monkeypatch):
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "main.tex").write_text(MAIN)
    (proj / "more.tex").write_text("\\section{More}\nSee \\href{https://x.org}{the site} for three more.\n")
    cfg = tmp_path / "projects.json"
    cfg.write_text(json.dumps({"default": "p", "projects": {"p": {"backend": "local", "path": str(proj)}}}))
    monkeypatch.setenv("OVERLEAF_MCP_CONFIG", str(cfg))
    monkeypatch.setenv("OVERLEAF_MCP_HOME", str(tmp_path / "home"))
    for var in ("OVERLEAF_PROJECT_ID", "OVERLEAF_GIT_TOKEN", "OVERLEAF_COOKIE"):
        monkeypatch.delenv(var, raising=False)
    registry.reset()
    return registry.workspace(None)


def test_plain_counting():
    assert count_words(r"This has $x^2$ math \cite{k} and~a \ref{s} ref.") == 6
    assert count_words(r"It's well-known that \emph{emphasis} counts.") == 5
    assert abstract_words(r"\begin{abstract} Two words \end{abstract}") == 2
    assert abstract_words("no abstract") is None


def test_document_counts(ws):
    r = ws.word_count()
    by = {s["title"]: s["words"] for s in r["sections"]}
    assert r["abstract"] == 5
    assert by == {"Intro": 15, "Detail": 5, "More": 6}  # Intro = its 9 words + "Detail" heading + 5
    assert r["total"] == 21 + 7  # main body (preamble and title excluded) + more.tex
