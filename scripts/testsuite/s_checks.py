"""Citation and cross-reference checks across included files."""

import json

import pytest

from agent import registry

MAIN = r"""\documentclass{article}
\begin{document}
\section{Intro}\label{sec:intro}
As shown by \citet{smith20} and \cite[p.~3]{jones19, ghost21}, see Fig.~\ref{fig:a}.
% \cite{commented} \ref{commented}
\input{sections/method}
\bibliography{refs,extra}
\end{document}
"""
METHOD = r"""\section{Method}\label{sec:method}
\begin{figure}\label{fig:a}\end{figure}
\begin{table}\label{fig:a}\end{table}
Back to \Cref{sec:intro,sec:missing} and \eqref{eq:none}. \parencite{smith20}
"""
BIB = """@article{smith20,
  author = {Smith, A.},
  title = {A},
  journal = {J},
  year = {2020}
}
@inproceedings{jones19,
  author = {Jones},
  title = {B},
  year = 2019,
}
@misc{unused22, title = {Never cited}}
@string{jcs = "Journal"}
@article{smith20, title={dup}}
"""


@pytest.fixture
def ws(tmp_path, monkeypatch):
    proj = tmp_path / "paper"
    (proj / "sections").mkdir(parents=True)
    (proj / "main.tex").write_text(MAIN)
    (proj / "sections/method.tex").write_text(METHOD)
    (proj / "refs.bib").write_text(BIB)
    cfg = tmp_path / "projects.json"
    cfg.write_text(json.dumps({"default": "p", "projects": {"p": {"backend": "local", "path": str(proj)}}}))
    monkeypatch.setenv("OVERLEAF_MCP_CONFIG", str(cfg))
    monkeypatch.setenv("OVERLEAF_MCP_HOME", str(tmp_path / "home"))
    for var in ("OVERLEAF_PROJECT_ID", "OVERLEAF_GIT_TOKEN", "OVERLEAF_COOKIE"):
        monkeypatch.delenv(var, raising=False)
    registry.reset()
    return registry.workspace(None)


def test_citations(ws):
    r = ws.check_citations()
    assert not r["ok"]
    assert r["bib_files"] == ["refs.bib"] and r["missing_bib_files"] == ["extra.bib"]
    assert r["undefined"] == [{"key": "ghost21", "cited_at": ["main.tex:4"]}]
    assert r["duplicates"] == [{"key": "smith20", "defined_at": ["refs.bib:1", "refs.bib:14"]}]
    assert r["unused"] == ["unused22"]
    assert {"key": "jones19", "type": "inproceedings", "missing": ["booktitle"], "where": "refs.bib:7"} in r["missing_fields"]
    assert r["cited_keys"] == 3  # smith20 cited twice, comment ignored


def test_references(ws):
    r = ws.check_references()
    assert not r["ok"]
    assert r["undefined"] == [
        {"label": "eq:none", "referenced_at": ["sections/method.tex:4"]},
        {"label": "sec:missing", "referenced_at": ["sections/method.tex:4"]},
    ]
    assert r["duplicates"] == [{"label": "fig:a", "defined_at": ["sections/method.tex:2", "sections/method.tex:3"]}]
    assert r["unused"] == ["sec:method"]


def test_bibitem_and_nocite_star(ws):
    ws.write(
        "main.tex",
        "\\documentclass{article}\\begin{document}\\nocite{*}\\cite{a}\n"
        "\\begin{thebibliography}{9}\\bibitem{a} A.\\bibitem[B]{b} B.\\end{thebibliography}\\end{document}\n",
    )
    r = ws.check_citations()
    assert r["ok"] and r["unused"] == [] and r["defined_keys"] == 2
