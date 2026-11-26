---
name: fit_page_limit
description: Bring any LaTeX document within a page limit without losing content that matters
arguments: page_limit, document, project, exclude_references, priorities
---
Using the overleaf MCP tools, make the document "{document}" (empty means the project's main file) in the Overleaf project "{project}" (empty means the default project) fit in {page_limit} page(s). Count references towards the limit unless exclude_references is "yes": "{exclude_references}".

What matters most to keep (may be empty):
<priorities>
{priorities}
</priorities>

Do this:
1. `pull`, then `compile` with where="overleaf" (or local if TeX is installed), `page_limit`={page_limit} and `exclude_references` set from above. Read the `layout`: which sections land on which page, `lines_over`, and the `overflow_text`.
2. If it already fits, say so and stop.
3. Cut in this order, recompiling after each round and stopping as soon as it fits: tighten wordy sentences and lines that end with one or two words; merge or drop the least important items (never the priorities above); shrink oversized figures or tables. Never change fonts, margins, line spacing or the template's layout macros to cheat a page limit unless I ask.
4. Changes are local until pushed and Overleaf compiles what is pushed: when compiling on Overleaf, show me the `diff` and push before each recompile only after I agree to the direction of the cuts.
5. Finish with the page count, what was cut or shortened, and the final `diff`.
