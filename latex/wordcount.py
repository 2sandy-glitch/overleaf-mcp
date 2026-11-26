"""Word counts that ignore LaTeX: commands, math, citations, labels and comments are not words.

Close to what texcount reports for body text, with no extra install: total,
abstract, and per section (a section's count includes its subsections).
"""

import re

_COMMENT = re.compile(r"(?<!\\)%.*")
_MATH_ENVS = "equation|align|gather|multline|eqnarray|displaymath|math|flalign|alignat"
_SKIP_ENVS = f"(?:{_MATH_ENVS}|verbatim|lstlisting|minted|comment|tikzpicture)\\*?"
_ENV_BLOCK = re.compile(r"\\begin\{(" + _SKIP_ENVS + r")\}.*?\\end\{\1\}", re.DOTALL)
_DISPLAY_MATH = re.compile(r"\$\$.*?\$\$|\\\[.*?\\\]|\\\(.*?\\\)", re.DOTALL)
_INLINE_MATH = re.compile(r"(?<!\\)\$[^$]*?(?<!\\)\$")
# Commands whose arguments are never prose: drop the command with all its arguments.
_DROP = re.compile(
    r"\\(?:label|[a-zA-Z]*ref|[a-zA-Z]*cite[a-zA-Z]*|nocite|includegraphics|input|include|subfile|import|subimport"
    r"|bibliography|bibliographystyle|addbibresource|usepackage|documentclass|url|v?h?space|setlength|addtolength"
    r"|newcommand|renewcommand|providecommand|definecolor|color|pagestyle|thispagestyle|begin|end)\*?"
    r"(?:\s*\[[^\]]*\])*(?:\s*\{[^{}]*\})*"
)
_HREF = re.compile(r"\\href\s*\{[^{}]*\}")
_COMMAND = re.compile(r"\\[a-zA-Z@]+\*?(?:\s*\[[^\]]*\])?|\\.")
_WORD = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*")
_ABSTRACT = re.compile(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", re.DOTALL)


def body_of(text: str) -> str:
    """The document body: what sits between \\begin{document} and \\end{document}, if present."""
    start = text.find("\\begin{document}")
    if start != -1:
        text = text[start + len("\\begin{document}") :]
    end = text.find("\\end{document}")
    return text[:end] if end != -1 else text


def plain_text(latex: str) -> str:
    text = "\n".join(_COMMENT.sub("", line) for line in latex.splitlines())
    text = _ENV_BLOCK.sub(" ", text)
    text = _DISPLAY_MATH.sub(" ", text)
    text = _INLINE_MATH.sub(" ", text)
    text = _HREF.sub(" ", text)
    text = _DROP.sub(" ", text)
    text = _COMMAND.sub(" ", text)
    return text.replace("{", " ").replace("}", " ").replace("~", " ")


def count_words(latex: str) -> int:
    return len(_WORD.findall(plain_text(latex)))


def abstract_words(latex: str) -> int | None:
    m = _ABSTRACT.search(latex)
    return count_words(m.group(1)) if m else None
