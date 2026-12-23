"""Write the Hugging Face model card. Every score is read from results/, never typed by hand.

    python -m scripts.build_model_card --repo <user>/<model> --out model_card.md
"""

import argparse
import json
from pathlib import Path

from text2sql.files import ROOT, write_text

GITHUB = "https://github.com/Krish-jain20/Fine-tuning"

TEMPLATE = """\
---
license: apache-2.0
language:
- en
base_model: {model}
base_model_relation: adapter
library_name: peft
pipeline_tag: text-generation
datasets:
- xlangai/spider
tags:
- text-to-sql
- lora
- qlora
---

# Qwen2.5-Coder 1.5B for text-to-SQL (LoRA adapter)

Turns a question and a database schema into a SQLite query. This is a LoRA adapter: a small set of
weights that is loaded on top of [{model}](https://huggingface.co/{model}).

It was made as a learning project, to measure how much QLoRA fine-tuning improves a small model.
The code, data splits and every model answer are on [GitHub]({github}).

## Results

Execution accuracy on {questions:,} questions about {databases} databases that were kept out of training
(Spider's dev set). An answer is correct if running it returns the same result as the reference query.

| Model | Correct | 95% interval |
|---|---|---|
| Untrained, simple prompt | {simple} |
| Untrained, strong prompt with six examples | {strong} |
| **This adapter, simple prompt** | {tuned} |

Compared on the same questions, the adapter gains {gain_simple} over the untrained model with the
simple prompt, and {gain_strong} over the strong prompt.

Don't compare these scores directly with published Spider results. They use one copy of each
database, while Spider's full test suite uses many and is stricter.

## Use it

```bash
pip install torch transformers peft
```

```python
{example}```

## Limits

- **It is wrong on more than a quarter of the test questions.** Check a query before you rely on it.
- **Run its SQL on a read-only connection**, with a time limit. It was not trained to refuse harmful
  requests.
- **It doesn't see your data.** It may search for `'Cat'` when the table stores `'cat'`.
- **It sometimes uses a column from the wrong table.** [Twenty random failures are explained
  here]({github}/blob/main/docs/failures.md).
- It was trained on English questions and SQLite only. Longer schemas than Spider's are untested.
- Only LoRA rank {rank} was trained, so another rank might do better.
- The base model may have seen Spider before this training. That affects both sides of the comparison.

## Training

| | |
|---|---|
| Method | QLoRA: 4-bit NF4 base, LoRA rank {rank}, alpha {alpha}, all linear layers |
| Data | {examples:,} questions on 126 databases from Spider |
| Passes over the data | {epochs} |
| Learning rate | {learning_rate}, with {batch} examples per update |
| Hardware | One {gpu}, {minutes:.0f} minutes |

The reasons for each choice are in [decisions.md]({github}/blob/main/docs/decisions.md).

## License and credit

The adapter is released under Apache 2.0, like its base model. It was trained on
[Spider](https://yale-lily.github.io/spider) by Yu et al.
([EMNLP 2018](https://aclanthology.org/D18-1425)), which is licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
"""


def percent(row: dict) -> str:
    low, high = row["interval_95"]
    return f"{row['correct'] / row['questions']:.1%} | {low:.1%} to {high:.1%}"


def points(row: dict) -> str:
    low, high = (100 * value for value in row["interval_95"])
    return f"{100 * row['value']:.1f} points (95% interval {low:.1f} to {high:.1f})"


def build(repo: str) -> str:
    report = json.loads((ROOT / "results/final/report.json").read_text("utf-8"))["all_questions"]
    training = json.loads((ROOT / "results/finetuned/rank16/training.json").read_text("utf-8"))
    scores = {
        name: percent({**row, "questions": report["questions"]})
        for name, row in report["accuracy"].items()
    }
    example = (ROOT / "examples" / "ask.py").read_text("utf-8")
    return TEMPLATE.format(
        model=training["model"],
        github=GITHUB,
        questions=report["questions"],
        databases=report["databases"],
        simple=scores["untrained_simple"],
        strong=scores["untrained_strong"],
        tuned=scores["fine_tuned"],
        gain_simple=points(report["gain_over_simple_prompt"]),
        gain_strong=points(report["gain_over_strong_prompt"]),
        example=example.split('"""\n\n', 1)[1].replace("REPO_ID", repo),
        rank=training["rank"],
        alpha=training["alpha_per_rank"] * training["rank"],
        examples=training["train_examples"],
        epochs=training["epochs"],
        learning_rate=training["learning_rate"],
        batch=training["batch_size"] * training["gradient_accumulation"],
        gpu=training["gpu"],
        minutes=training["minutes_since_last_start"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    write_text(args.out, build(args.repo))
    print(f"Wrote {args.out}")
