"""Check that QLoRA training works on this GPU, before we build step 3 on it.

    python -m scripts.check_training

Takes a few training steps on the same small batch. The loss must stay a real number and fall.
The adapter is thrown away.
"""

import argparse
import time
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, BitsAndBytesConfig

from text2sql.files import ROOT, SPIDER, database_path, read_examples, write_json
from text2sql.model import MODEL, REVISION, load_tokenizer, to_text
from text2sql.prepare import squash
from text2sql.prompts import describe_schema, simple_prompt

STEPS = 10
BATCH = 4


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--revision", default=REVISION)
    parser.add_argument("--spider", type=Path, default=SPIDER)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "training_check.json")
    args = parser.parse_args()

    torch.manual_seed(0)
    gpu = torch.cuda.is_available()
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        revision=args.revision,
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
    model = prepare_model_for_kbit_training(model)
    lora = LoraConfig(r=16, lora_alpha=32, target_modules="all-linear", task_type="CAUSAL_LM")
    model = get_peft_model(model, lora)
    model.train()

    tokenizer = load_tokenizer(args.model, args.revision)
    texts = []
    for example in read_examples("train")[:BATCH]:
        schema = describe_schema(database_path(args.spider, example.db_id))
        question = to_text(tokenizer, simple_prompt(schema, example.question))
        texts.append(question + squash(example.query) + tokenizer.eos_token)
    batch = tokenizer(texts, return_tensors="pt", padding=True, add_special_tokens=False)
    batch = batch.to(model.device)
    labels = batch["input_ids"].masked_fill(batch["attention_mask"] == 0, -100)

    weights = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(weights, lr=2e-4)
    # fp16 can't hold very small gradients, so the scaler enlarges them before they are stored.
    scaler = torch.amp.GradScaler(enabled=gpu)
    losses = []
    started = time.monotonic()
    for _ in range(STEPS):
        with torch.autocast(model.device.type, dtype=torch.float16, enabled=gpu):
            loss = model(**batch, labels=labels).loss
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(weights, 1.0)
        scaler.step(optimizer)
        scaler.update()
        optimizer.zero_grad()
        losses.append(round(loss.item(), 4))

    passed = all(loss == loss for loss in losses) and losses[-1] < losses[0]
    result = {
        "model": args.model,
        "revision": args.revision,
        "gpu": torch.cuda.get_device_name(0) if gpu else None,
        "four_bit": gpu,
        "batch_size": BATCH,
        "losses": losses,
        "seconds_per_step": round((time.monotonic() - started) / STEPS, 2),
        "peak_gpu_memory_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2) if gpu else None,
        "passed": passed,
    }
    write_json(args.out, result)
    print(result)
    if not passed:
        raise SystemExit("The training check failed.")


if __name__ == "__main__":
    main()
