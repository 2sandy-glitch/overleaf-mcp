"""Pre-submission checks on the LaTeX source: citations and cross-references.

Works on the source, so it needs no compile: every \\cite against the .bib
files (or \\bibitem list), every \\ref against the \\label-s, across the main
file and everything it includes. Locations are given as path:line.
"""

import posixpath
import re
from collections import defaultdict

_COMMENT = re.compile(r"(?<!\\)%.*")
_CITE = re.compile(r"\\(?:[a-zA-Z]*cite[a-zA-Z]*|nocite)\*?(?:\s*\[[^\]]*\]){0,2}\s*\{([^}]*)\}")
_BIBITEM = re.compile(r"\\bibitem\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}")
_BIBLIOGRAPHY = re.compile(r"\\bibliography\s*\{([^}]+)\}")
_ADDBIB = re.compile(r"\\addbibresource\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}")
_LABEL = re.compile(r"\\label\s*\{([^}]+)\}")
_REF = re.compile(
    r"\\(?:ref|eqref|pageref|autoref|nameref|vref|vpageref|cref|Cref|cpageref|Cpageref|labelcref|crefrange|Crefrange)\*?\s*\{([^}]+)\}"
)
_ENTRY = re.compile(r"@\s*(\w+)\s*[{(]\s*([^,\s]+)\s*,", re.IGNORECASE)
_FIELD = re.compile(r"^\s*([A-Za-z][\w-]*)\s*=", re.MULTILINE)
_SKIP_TYPES = {"string", "comment", "preamble"}

# Fields BibTeX/biblatex styles need to print an entry; alternatives separated by "|".
REQUIRED = {
    "article": ["author", "title", "journal|journaltitle", "year|date"],
    "inproceedings": ["author", "title", "booktitle", "year|date"],
    "conference": ["author", "title", "booktitle", "year|date"],
    "book": ["author|editor", "title", "publisher", "year|date"],
    "incollection": ["author", "title", "booktitle", "publisher", "year|date"],
    "phdthesis": ["author", "title", "school|institution", "year|date"],
    "mastersthesis": ["author", "title", "school|institution", "year|date"],
    "techreport": ["author", "title", "institution", "year|date"],
    "misc": ["title"],
    "online": ["title", "url"],
}


def _scan(files: dict[str, str], pattern: re.Pattern) -> dict[str, list[str]]:
    """{key: ["path:line", ...]} for every comma-separated key the pattern captures."""
    found: dict[str, list[str]] = defaultdict(list)
    for path, text in files.items():
        for n, line in enumerate(text.splitlines(), 1):
            for m in pattern.finditer(_COMMENT.sub("", line)):
                for key in m.group(1).split(","):
                    if key.strip():
                        found[key.strip()].append(f"{path}:{n}")
    return dict(found)


def bib_files(files: dict[str, str], main_dir: str) -> list[str]:
    """.bib paths named by \\bibliography / \\addbibresource, relative to the main file's folder."""
    out = []
    for text in files.values():
        text = "\n".join(_COMMENT.sub("", l) for l in text.splitlines())
        names = [n for m in _BIBLIOGRAPHY.finditer(text) for n in m.group(1).split(",")]
        names += [m.group(1) for m in _ADDBIB.finditer(text)]
        for name in names:
            name = name.strip()
            if name:
                path = posixpath.normpath(posixpath.join(main_dir or ".", name if name.endswith(".bib") else name + ".bib"))
                if path not in out:
                    out.append(path)
    return out


def parse_bib(path: str, text: str) -> list[dict]:
    """Entries of one .bib file: key, type, the fields present, and the line it starts on."""
    entries = []
    starts = list(_ENTRY.finditer(text))
    for i, m in enumerate(starts):
        kind = m.group(1).lower()
        if kind in _SKIP_TYPES:
            continue
        body = text[m.end() : starts[i + 1].start() if i + 1 < len(starts) else len(text)]
        entries.append(
            {
                "key": m.group(2),
                "type": kind,
                "fields": {f.lower() for f in _FIELD.findall(body)},
                "where": f"{path}:{text.count(chr(10), 0, m.start()) + 1}",
            }
        )
    return entries


def check_citations(files: dict[str, str], bibs: dict[str, str | None]) -> dict:
    """files: document .tex texts; bibs: {bib path: text, or None if the file is missing}."""
    cited = _scan(files, _CITE)
    nocite_all = "*" in cited
    cited.pop("*", None)

    defined: dict[str, list[str]] = defaultdict(list)
    missing_fields = []
    for path, text in bibs.items():
        for e in parse_bib(path, text or ""):
            defined[e["key"]].append(e["where"])
            need = REQUIRED.get(e["type"], [])
            lacking = [f.split("|")[0] for f in need if not any(alt in e["fields"] for alt in f.split("|"))]
            if lacking:
                missing_fields.append({"key": e["key"], "type": e["type"], "missing": lacking, "where": e["where"]})
    for key, where in _scan(files, _BIBITEM).items():
        defined[key].extend(where)

    undefined = [{"key": k, "cited_at": v} for k, v in sorted(cited.items()) if k not in defined]
    unused = [] if nocite_all else sorted(k for k in defined if k not in cited)
    duplicates = [{"key": k, "defined_at": v} for k, v in sorted(defined.items()) if len(v) > 1]
    return {
        "ok": not undefined and not duplicates and not [b for b, t in bibs.items() if t is None],
        "bib_files": [b for b, t in bibs.items() if t is not None],
        "missing_bib_files": [b for b, t in bibs.items() if t is None],
        "cited_keys": len(cited),
        "defined_keys": len(defined),
        "undefined": undefined,
        "duplicates": duplicates,
        "unused": unused,
        "missing_fields": missing_fields,
    }


def check_references(files: dict[str, str]) -> dict:
    labels = _scan(files, _LABEL)
    refs = _scan(files, _REF)
    undefined = [{"label": k, "referenced_at": v} for k, v in sorted(refs.items()) if k not in labels]
    duplicates = [{"label": k, "defined_at": v} for k, v in sorted(labels.items()) if len(v) > 1]
    return {
        "ok": not undefined and not duplicates,
        "labels": len(labels),
        "references": sum(len(v) for v in refs.values()),
        "undefined": undefined,
        "duplicates": duplicates,
        "unused": sorted(k for k in labels if k not in refs),
    }
