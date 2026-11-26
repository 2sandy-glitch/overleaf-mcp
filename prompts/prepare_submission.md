---
name: prepare_submission
description: Pre-submission check of a paper, thesis or report: build, citations, references, page and word limits
arguments: document, project, page_limit, exclude_references, abstract_word_limit, anonymous
---
Using the overleaf MCP tools, check that the document "{document}" (empty means the main file) in the Overleaf project "{project}" (empty means the default project) is ready to submit.

Limits (empty means none): page limit "{page_limit}" (references excluded: "{exclude_references}"), abstract word limit "{abstract_word_limit}". Double-blind / anonymous submission: "{anonymous}".

Do this, reporting each item as pass / fix needed:
1. `pull`, then `compile` (page_limit as above). Report errors with file and line, and warnings worth fixing (undefined references or citations, overfull boxes in the text).
2. `check_citations`: undefined keys, duplicate keys, missing .bib files, entries missing required fields. List unused entries but do not delete them unless I ask.
3. `check_references`: undefined `\ref`s and duplicate `\label`s.
4. `page_layout` / the compile layout against the page limit; `word_count` for the abstract limit.
5. If anonymous is "yes": `search` for author names, affiliations, e-mail addresses, \thanks, acknowledgements, funding numbers and self-identifying links or repository URLs, and list what would reveal the authors.
6. Summarise as a checklist. Propose fixes, make them only after I agree, show the `diff`, and push only when I say so. Offer to `export_pdf` the final PDF.
