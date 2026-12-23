"""Ask the model every question in one split and save its answers.

    python -m scripts.run_model --split validation --prompt simple

Run it again after an interruption and it continues where it stopped.
Scoring is a separate step (scripts/score_answers.py), so answers can be re-scored without a GPU.
"""

import argparse
import hashlib
import json
import platform
import subprocess
import time
from pathlib import Path

import torch
import transformers

from text2sql.files import (
    ROOT,
    SPIDER,
    database_path,
    read_examples,
    read_jsonl,
    write_json,
    write_jsonl,
)
from text2sql.model import (
    MAX_NEW_TOKENS,
    MODEL,
    REVISION,
    generate,
    load_model,
    load_tokenizer,
    to_text,
)
from text2sql.prompts import describe_schema, pick_examples, simple_prompt, strong_prompt


def build_texts(tokenizer, examples, prompt: str, spider: Path) -> dict[str, str]:
    shots = pick_examples(read_examples("train")) if prompt == "strong" else []
    schemas = {
        db_id: describe_schema(database_path(spider, db_id))
        for db_id in {example.db_id for example in [*examples, *shots]}
    }
    solved = [(schemas[shot.db_id], shot) for shot in shots]
    texts = {}
    for example in examples:
        schema = schemas[example.db_id]
        messages = (
            strong_prompt(schema, example.question, solved)
            if prompt == "strong"
            else simple_prompt(schema, example.question)
        )
        texts[example.id] = to_text(tokenizer, messages)
    return texts


def git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return result.stdout.strip() or None


def finished_answers(path: Path) -> list[dict]:
    """Read saved answers. A crash can cut off the last line, so drop it if it is broken."""
    if not path.exists():
        return []
    text = path.read_text("utf-8")
    if not text.endswith("\n"):
        path.write_text(text[: text.rfind("\n") + 1], encoding="utf-8")
    return read_jsonl(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("validation", "test"), required=True)
    parser.add_argument("--prompt", choices=("simple", "strong"), required=True)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--revision", default=REVISION)
    parser.add_argument("--adapter", type=Path, help="folder with fine-tuned LoRA weights")
    parser.add_argument("--spider", type=Path, default=SPIDER)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "baseline")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--limit", type=int, help="only the first N questions, for a quick check")
    args = parser.parse_args()

    examples = read_examples(args.split)[: args.limit]
    tokenizer = load_tokenizer(args.model, args.revision)
    texts = build_texts(tokenizer, examples, args.prompt, args.spider)
    settings = {
        "model": args.model,
        "revision": args.revision,
        "split": args.split,
        "prompt": args.prompt,
        "questions": len(examples),
        "prompts_sha256": hashlib.sha256(json.dumps(texts, sort_keys=True).encode()).hexdigest(),
        "max_new_tokens": MAX_NEW_TOKENS,
        "batch_size": args.batch_size,
        "dtype": "float16" if torch.cuda.is_available() else "float32",
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "versions": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "transformers": transformers.__version__,
        },
    }

    if args.adapter:
        weights = (args.adapter / "adapter_model.safetensors").read_bytes()
        settings["adapter"] = {
            "rank": json.loads((args.adapter / "adapter_config.json").read_text("utf-8"))["r"],
            "sha256": hashlib.sha256(weights).hexdigest(),
        }

    name = f"{args.prompt}_{args.split}"
    settings_path = args.out / f"{name}.settings.json"
    answers_path = args.out / f"{name}.answers.jsonl"
    done = {row["id"] for row in finished_answers(answers_path)}
    if done:
        saved = json.loads(settings_path.read_text("utf-8"))
        saved.pop("git_commit")
        if saved != settings:
            raise SystemExit(f"{answers_path} was made with other settings. Move it away first.")
    else:
        write_json(settings_path, {**settings, "git_commit": git_commit()})

    # Similar lengths together means less padding. Longest first shows a memory problem at once.
    todo = sorted((id for id in texts if id not in done), key=lambda id: (-len(texts[id]), id))
    if todo:
        model = load_model(args.model, args.revision, args.adapter)
    started = time.monotonic()
    with answers_path.open("a", encoding="utf-8") as file:
        for start in range(0, len(todo), args.batch_size):
            ids = todo[start : start + args.batch_size]
            answers = generate(model, tokenizer, [texts[id] for id in ids], MAX_NEW_TOKENS)
            for id, (output, cut_off) in zip(ids, answers):
                row = {"id": id, "output": output, "cut_off": cut_off}
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            count = len(done) + start + len(ids)
            minutes = (time.monotonic() - started) / 60
            print(f"{name}: {count}/{len(texts)} answers, {minutes:.1f} min", flush=True)

    # Put the finished file in question order, so that two runs are easy to compare.
    write_jsonl(answers_path, sorted(read_jsonl(answers_path), key=lambda row: row["id"]))


if __name__ == "__main__":
    main()
