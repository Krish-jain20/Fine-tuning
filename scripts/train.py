"""Fine-tune the model with QLoRA on the training split.

    python -m scripts.train --rank 16

Run the same command again after an interruption and it continues from the last checkpoint.
The test set is never read here. Validation is only used to watch the loss.
"""

import argparse
import json
import os
import platform
import secrets
import time
from pathlib import Path

# Kaggle has two GPUs. The trainer would split every batch over both, which 4-bit models don't
# support well, so show it only one. This must happen before torch is imported.
os.environ["CUDA_VISIBLE_DEVICES"] = "0"

import peft  # noqa: E402
import torch  # noqa: E402
import transformers  # noqa: E402
import trl  # noqa: E402
import wandb  # noqa: E402
from datasets import Dataset  # noqa: E402
from peft import LoraConfig, prepare_model_for_kbit_training  # noqa: E402
from transformers import AutoModelForCausalLM, BitsAndBytesConfig  # noqa: E402
from trl import SFTConfig, SFTTrainer  # noqa: E402

from scripts.run_model import git_commit  # noqa: E402
from text2sql.files import ROOT, SPIDER, database_path, read_examples, write_json  # noqa: E402
from text2sql.model import MODEL, REVISION, load_tokenizer  # noqa: E402
from text2sql.prompts import describe_schema, training_messages  # noqa: E402

# The same for every rank, so that a comparison of ranks changes one thing only.
TRAINING = {
    "epochs": 2,
    "batch_size": 4,
    "gradient_accumulation": 4,
    "learning_rate": 2e-4,
    "warmup_share": 0.05,
    "max_grad_norm": 1.0,
    "lora_dropout": 0.05,
    # LoRA multiplies its update by alpha / rank. Keeping that at 2 stops a change of rank from
    # also changing how strongly the update counts.
    "alpha_per_rank": 2,
    "target_modules": "all-linear",
    "seed": 42,
}


def build_dataset(split: str, spider: Path, limit: int | None) -> Dataset:
    examples = read_examples(split)[:limit]
    schemas = {
        db_id: describe_schema(database_path(spider, db_id))
        for db_id in {example.db_id for example in examples}
    }
    return Dataset.from_list([training_messages(schemas[e.db_id], e) for e in examples])


def load_4bit(name: str, revision: str):
    """Load the model for training. Without a GPU it stays in full precision, for tests."""
    gpu = torch.cuda.is_available()
    model = AutoModelForCausalLM.from_pretrained(
        name,
        revision=revision,
        dtype=torch.float16 if gpu else torch.float32,
        device_map={"": 0 if gpu else "cpu"},
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        )
        if gpu
        else None,
    )
    return prepare_model_for_kbit_training(model)


def last_checkpoint(folder: Path) -> Path | None:
    """The newest complete checkpoint. trainer_state.json is the last file to be written."""
    complete = [path.parent for path in folder.glob("checkpoint-*/trainer_state.json")]
    return max(complete, key=lambda path: int(path.name.split("-")[1]), default=None)


def start_or_resume(folder: Path, settings: dict) -> Path | None:
    """Return the checkpoint to continue from. Refuse to mix two different runs."""
    path = folder / "settings.json"
    if path.exists() and json.loads(path.read_text("utf-8")) != settings:
        raise SystemExit(f"{folder} holds a run with other settings. Move it away first.")
    write_json(path, settings)
    return last_checkpoint(folder)


def start_charts(folder: Path, rank: int) -> str:
    """Use Weights & Biases if there is a key. A resumed run continues the same chart.

    Charts are optional: if the service refuses the run, keep the log in a local folder instead of
    stopping. It can be uploaded later with `wandb sync`. The losses are also in training.json.
    """
    if not os.environ.get("WANDB_API_KEY"):
        print("No WANDB_API_KEY, so nothing is sent to Weights & Biases.")
        return "none"
    id_file = folder / "wandb_id.txt"
    if not id_file.exists():
        id_file.write_text(f"rank{rank}-{secrets.token_hex(4)}")
    options = {
        "project": os.environ.get("WANDB_PROJECT", "text-to-sql-qlora"),
        "id": id_file.read_text(),
        "name": f"rank{rank}",
        "dir": str(folder),
    }
    try:
        wandb.init(resume="allow", **options)
    except wandb.errors.Error as error:
        print(f"Weights & Biases refused the run: {error}")
        print(f"Training continues. The log is saved in {folder / 'wandb'}")
        wandb.init(mode="offline", **options)
    return "wandb"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rank", type=int, required=True)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--revision", default=REVISION)
    parser.add_argument("--spider", type=Path, default=SPIDER)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs", help="checkpoints and adapter")
    parser.add_argument("--results", type=Path, default=ROOT / "results" / "finetuned")
    parser.add_argument("--save-every", type=int, default=100, help="steps between checkpoints")
    parser.add_argument("--limit", type=int, help="only the first N examples, for a quick check")
    args = parser.parse_args()

    gpu = torch.cuda.is_available()
    settings = {
        "model": args.model,
        "revision": args.revision,
        "rank": args.rank,
        **TRAINING,
        "save_every": args.save_every,
        "limit": args.limit,
        "quantization": "nf4 with double quantization" if gpu else None,
        "gpu": torch.cuda.get_device_name(0) if gpu else None,
        "versions": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "peft": peft.__version__,
            "trl": trl.__version__,
        },
    }
    folder = args.runs / f"rank{args.rank}"
    adapter = folder / "adapter"
    results_path = args.results / f"rank{args.rank}" / "training.json"
    folder.mkdir(parents=True, exist_ok=True)
    checkpoint = start_or_resume(folder, settings)
    if adapter.exists() and (folder / "training.json").exists():
        print(f"Rank {args.rank} is already trained.")
        write_json(results_path, json.loads((folder / "training.json").read_text("utf-8")))
        return
    print(f"Continuing from {checkpoint}" if checkpoint else "Starting from the beginning")

    config = SFTConfig(
        output_dir=str(folder),
        run_name=f"rank{args.rank}",
        report_to=start_charts(folder, args.rank),
        num_train_epochs=TRAINING["epochs"],
        per_device_train_batch_size=TRAINING["batch_size"],
        per_device_eval_batch_size=TRAINING["batch_size"],
        gradient_accumulation_steps=TRAINING["gradient_accumulation"],
        learning_rate=TRAINING["learning_rate"],
        lr_scheduler_type="linear",
        warmup_steps=TRAINING["warmup_share"],
        max_grad_norm=TRAINING["max_grad_norm"],
        seed=TRAINING["seed"],
        # Similar lengths together means less padding, so training is faster.
        train_sampling_strategy="group_by_length",
        # The library cuts examples at 1,024 tokens by default. That would silently remove the
        # question and the SQL from the largest schemas.
        max_length=None,
        # The T4 has no hardware support for bf16.
        fp16=gpu,
        bf16=False,
        activation_checkpointing=True,
        logging_steps=10,
        eval_strategy="steps",
        eval_steps=args.save_every,
        save_strategy="steps",
        save_steps=args.save_every,
        save_total_limit=2,
    )
    trainer = SFTTrainer(
        model=load_4bit(args.model, args.revision),
        args=config,
        train_dataset=build_dataset("train", args.spider, args.limit),
        eval_dataset=build_dataset("validation", args.spider, args.limit),
        processing_class=load_tokenizer(args.model, args.revision),
        peft_config=LoraConfig(
            r=args.rank,
            lora_alpha=TRAINING["alpha_per_rank"] * args.rank,
            lora_dropout=TRAINING["lora_dropout"],
            target_modules=TRAINING["target_modules"],
            task_type="CAUSAL_LM",
        ),
    )
    started = time.monotonic()
    trainer.train(resume_from_checkpoint=str(checkpoint) if checkpoint else None)
    minutes = (time.monotonic() - started) / 60
    final = trainer.evaluate()
    if final["eval_loss"] != final["eval_loss"]:
        raise SystemExit("The loss is not a number, so the training failed.")

    trainer.save_model(str(adapter))
    history = trainer.state.log_history
    result = {
        **settings,
        "git_commit": git_commit(),
        "train_examples": len(trainer.train_dataset),
        "steps": trainer.state.global_step,
        "trainable_parameters": trainer.model.num_parameters(only_trainable=True),
        "resumed_from_step": int(checkpoint.name.split("-")[1]) if checkpoint else None,
        "minutes_since_last_start": round(minutes, 1),
        "peak_gpu_memory_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2) if gpu else None,
        "final_validation_loss": round(final["eval_loss"], 4),
        "training_loss": [
            {"step": row["step"], "loss": row["loss"]} for row in history if "loss" in row
        ],
        # The last evaluation can appear twice, so keep one value for each step.
        "validation_loss": [
            {"step": step, "loss": loss}
            for step, loss in {
                row["step"]: row["eval_loss"] for row in history if "eval_loss" in row
            }.items()
        ],
    }
    write_json(folder / "training.json", result)
    write_json(results_path, result)
    print(f"Rank {args.rank}: final validation loss {result['final_validation_loss']}")


if __name__ == "__main__":
    main()
