# overleaf-mcp

[![tests](https://github.com/2sandy-glitch/overleaf-mcp/actions/workflows/tests.yml/badge.svg)](https://github.com/2sandy-glitch/overleaf-mcp/actions/workflows/tests.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![version 0.3.0](https://img.shields.io/badge/version-0.3.0-informational)

An MCP server that lets Claude Code (or any MCP client) work on LaTeX projects in Overleaf: papers, theses, reports, CVs, lecture notes. You say what you want in plain language; Claude reads the source, edits it, checks it, shows you the diff, and saves it back to Overleaf once you agree.

It works on Overleaf's **free plan**. Edits stay on your machine until you approve a push, and a push never overwrites a co-author's change to the same lines.

## What it can do

- **Read and edit by section**, across `\input` / `\include` / `\subfile` / `\import`, so a thesis split into chapter files works like a single file.
- **Compile on Overleaf** (no TeX needed locally) or with local `latexmk`/`tectonic`, with errors reported by file and line.
- **Check page limits**: which section lands on which page, whether "8 pages + references" holds, and the exact text that spills over.
- **Check citations and cross-references** before submitting: undefined `\cite` keys and `\ref`s with file:line, duplicate keys and labels, unused `.bib` entries, entries missing required fields.
- **Count words** the way readers mean it (no commands, math or citations), per section and for the abstract.
- **Handle several documents per project** (paper + supplement + rebuttal), each with its own PDF, and export any PDF to a folder.
- **Create projects** blank or as a copy of a template, or start working on an existing one, without leaving Claude.
- **Playbooks** as slash commands: `prepare_submission`, `fit_page_limit`, `respond_to_reviewers`, `edit_document`, `tailor_resume`. You can add your own as markdown files.

## How it reaches Overleaf

| Backend | Overleaf plan | Sign-in | Notes |
| --- | --- | --- | --- |
| `overleaf-web` | Free or paid | Browser sign-in (`./entry.sh login`) | Uses the same endpoints as the Overleaf web editor. They are not a public API, may change without notice, and automating them may go against Overleaf's terms, so keep usage personal and light. A session lasts about 5 days from its last use. |
| `overleaf-git` | Paid (Git integration) | Git token | Official and stable. Run `login` as well to compile on Overleaf. |
| `git` / `local` | n/a | Optional token | Any git host, or a plain folder on your computer. |

## Setup

Needs Python 3.12+ with [uv](https://docs.astral.sh/uv/), git, and Claude Code.

```bash
git clone https://github.com/2sandy-glitch/overleaf-mcp.git
cd overleaf-mcp
./entry.sh setup      # installs dependencies, creates ~/.config/overleaf-mcp/projects.json (mode 600)
./entry.sh login      # sign in to Overleaf and pick a project
./entry.sh register   # adds the server to Claude Code for your user
```

`login` opens Chrome, Chromium, Edge or Brave with a separate profile on the Overleaf sign-in page. Sign in as you normally do (password, Google, SSO); the window closes by itself. Your password never passes through this tool. It then lists your projects and adds the one you pick.

**Over SSH (including VS Code Remote-SSH)**, a window would open on the remote screen, so `login` asks you to paste the session instead: sign in to overleaf.com in your own browser, press F12, open **Application** (Firefox: **Storage**) → **Cookies** → `https://www.overleaf.com`, copy the value of `overleaf_session2` (it starts with `s%3A`) and paste it. Nothing shows while you paste. `--paste` and `--browser` force either mode.

Restart Claude Code and run `/mcp`: `overleaf` should be connected. For the Git bridge, another git host or a local folder, see [projects.example.json](projects.example.json).

**Optional:** `sudo apt install poppler-utils` enables the page-layout report; `latexmk` (TeX Live) or `tectonic` enables local compiles.

## Using it

Ask in plain language, for example:

> Pull my paper, run the submission checks for an 8-page limit with references excluded, and tell me what to fix.

> Copy my "Lab report template" project into a new project called "Report week 6" and make it the default.

> Rewrite the related-work section to cover these three papers, then compile and show me the diff.

Or use a playbook as a slash command:

```
/mcp__overleaf__prepare_submission
/mcp__overleaf__fit_page_limit
/mcp__overleaf__respond_to_reviewers
/mcp__overleaf__edit_document
/mcp__overleaf__tailor_resume
```

Typical flow: `pull` → `outline` / `read_section` → `replace_section` / `edit_file` → `diff` → you approve → `push` → `compile`.

## Tools

| Area | Tools | Effect |
| --- | --- | --- |
| Projects | `list_projects`, `list_overleaf_projects` | Read only |
| | `create_project` | Creates a project on Overleaf (blank or a copy) |
| | `add_project`, `set_default_project` | Change the local config only |
| Sync | `pull` | Fetch from Overleaf, keeping local edits |
| | `status`, `diff` | Read only |
| | `push` | Publish to Overleaf; refuses on a clash with a co-author |
| | `discard_changes` | Drops local edits |
| Files | `list_files`, `read_file`, `search` | Read only |
| | `write_file`, `edit_file`, `move_file`, `import_file` | Local copy only |
| | `delete_file` | Local copy only, removed on Overleaf at the next push |
| Structure | `outline`, `read_section` | Read only, across included files |
| | `replace_section` | Edits whichever file holds the section |
| Documents | `list_documents` | Every `.tex` with `\documentclass`, with its latest PDF |
| | `compile` | On Overleaf or locally; errors, warnings, pages; layout with `page_limit` |
| | `page_layout` | Layout of the latest PDF without recompiling |
| | `export_pdf` | Copies a document's PDF to a folder or file path |
| Checks | `check_citations`, `check_references`, `word_count` | Read only, from the source, no compile needed |

Working copies are kept in `~/.local/share/overleaf-mcp/workspaces/<project>/` and builds in `~/.local/share/overleaf-mcp/builds/<project>/`.

## Your own playbooks

Put `<name>.md` in `~/.config/overleaf-mcp/recipes/` with frontmatter (`name`, `description`, `arguments`) and a body that uses `{argument}` placeholders; a file with the same name as a built-in one replaces it. Copy any file in [prompts/](prompts/) as a starting point, then restart Claude Code.

## Development

```bash
./entry.sh testsuite   # end-to-end tests against a fake Overleaf and bare git repos
./entry.sh checks      # syntax, imports at the top of files, no committed tokens
```

Code layout and how to extend each part: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Changes per version: [CHANGELOG.md](CHANGELOG.md).

Independent project, not affiliated with or endorsed by Overleaf. Licensed under [MIT](LICENSE).
