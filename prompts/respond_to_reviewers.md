---
name: respond_to_reviewers
description: Revise a paper for reviewer comments and draft the point-by-point response
arguments: reviews, document, project, response_file
---
Using the overleaf MCP tools, revise the document "{document}" (empty means the main file) in the Overleaf project "{project}" (empty means the default project) for these reviews:

<reviews>
{reviews}
</reviews>

Do this:
1. `pull`, then `outline` the document and read the sections the reviews touch.
2. Split the reviews into numbered points (R1.1, R1.2, R2.1...). For each, propose: the change to the paper (or why no change is needed), and where it goes. Do not invent results, experiments, data or citations; where a point needs new work from me, mark it "NEEDS AUTHOR INPUT".
3. After I agree with the plan, make the edits with `replace_section` / `edit_file`, keeping the template's macros. Run `check_references` and `check_citations` afterwards.
4. Write the response letter to "{response_file}" (empty means response.tex) in the project: for each point, the reviewer's comment, our reply, and what changed with section names.
5. `compile` and show the `diff`. Push only after I say yes.
