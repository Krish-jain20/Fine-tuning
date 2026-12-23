"""Upload the fine-tuned adapter and its model card to Hugging Face, as a private model.

    HF_TOKEN=... python -m scripts.publish_model --adapter <folder>

The model stays private until its owner makes it public in the model's settings.
"""

import argparse
import hashlib
import json
from pathlib import Path

from huggingface_hub import CommitOperationAdd, HfApi

from scripts.build_model_card import build
from text2sql.files import ROOT, write_text

NAME = "qwen2.5-coder-1.5b-text-to-sql-lora"
# Leave out training_args.bin, which nobody needs, and the automatic README.
FILES = ("adapter_config.json", "adapter_model.safetensors")


def check_adapter(folder: Path) -> None:
    """Publish only the exact weights that took the final test."""
    settings = json.loads((ROOT / "results/final/simple_test.settings.json").read_text("utf-8"))
    actual = hashlib.sha256((folder / "adapter_model.safetensors").read_bytes()).hexdigest()
    if actual != settings["adapter"]["sha256"]:
        raise SystemExit(f"{folder} is not the model that took the final test.")


def publish(folder: Path, api: HfApi) -> str:
    check_adapter(folder)
    repo = f"{api.whoami()['name']}/{NAME}"
    api.create_repo(repo, private=True, exist_ok=True)
    operations = [CommitOperationAdd(name, str(folder / name)) for name in FILES]
    operations.append(CommitOperationAdd("README.md", build(repo).encode("utf-8")))
    api.create_commit(repo, operations, commit_message="Add the LoRA adapter and model card")
    return repo


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--example", type=Path, help="also write the code example to this file")
    args = parser.parse_args()
    name = publish(args.adapter, HfApi())
    if args.example:
        source = (ROOT / "examples" / "ask.py").read_text("utf-8")
        write_text(args.example, source.replace("REPO_ID", name))
    print(f"Uploaded: https://huggingface.co/{name}")
