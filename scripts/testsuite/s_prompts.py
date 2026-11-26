"""Every shipped prompt parses, uses all its arguments, and renders."""

from pathlib import Path

import pytest

from prompts.loader import load_recipes, parse_recipe, recipe_function
from src import ROOT

FILES = sorted((ROOT / "prompts").glob("*.md"))


def test_expected_prompts_ship():
    names = {parse_recipe(f).name for f in FILES}
    assert {"edit_document", "tailor_resume", "fit_page_limit", "prepare_submission", "respond_to_reviewers"} <= names
    assert len(names) == len(FILES)  # unique names


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_prompt_is_complete(path: Path):
    r = parse_recipe(path)
    assert r.description and r.arguments
    for arg in r.arguments:
        assert "{" + arg + "}" in r.body, f"{arg} is declared but never used"
    first = r.arguments[0]
    text = recipe_function(r)(**{first: "VALUE-1"})
    assert "VALUE-1" in text and "{" + first + "}" not in text


def test_user_recipes_override_builtin(tmp_path):
    (tmp_path / "edit_document.md").write_text("---\nname: edit_document\ndescription: mine\narguments: instruction\n---\n{instruction}\n")
    assert load_recipes([ROOT / "prompts", tmp_path])["edit_document"].description == "mine"
