import re

from scripts.build_model_card import build
from text2sql.files import ROOT
from text2sql.prompts import simple_prompt


def test_example_uses_the_prompt_the_model_was_trained_on():
    source = (ROOT / "examples" / "ask.py").read_text("utf-8")
    values = {}
    exec(source[source.index("schema = ") : source.index("gpu = ")], values)
    assert values["messages"] == simple_prompt(values["schema"], values["question"])


def test_card_has_the_final_scores_and_a_working_example():
    card = build("someone/some-model")
    assert "| Untrained, simple prompt | 65.2% | " in card
    assert "| **This adapter, simple prompt** | 72.1% | " in card
    assert "gains 7.0 points (95% interval 3.1 to 11.6)" in card
    example = re.search(r"```python\n(.*?)```", card, re.DOTALL)[1]
    compile(example, "example", "exec")
    assert 'ADAPTER = "someone/some-model"' in example
    assert "REPO_ID" not in card
