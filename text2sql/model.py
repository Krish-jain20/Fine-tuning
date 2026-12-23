"""Load the model and generate answers."""

from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
# A fixed version, so that a later change to the model page can't change our results.
REVISION = "2e1fd397ee46e1388853d2af2c993145b0f1098a"
MAX_NEW_TOKENS = 256


def load_tokenizer(name: str = MODEL, revision: str | None = REVISION):
    # Padding goes on the left, so that every answer starts right after its question.
    return AutoTokenizer.from_pretrained(name, revision=revision, padding_side="left")


def load_model(
    name: str = MODEL, revision: str | None = REVISION, adapter: Path | None = None
):
    """fp16 on a GPU, because the T4 has no fast bf16. Full precision on a CPU, for tests.

    With an adapter, add the fine-tuned LoRA weights on top of the same base model.
    """
    gpu = torch.cuda.is_available()
    model = AutoModelForCausalLM.from_pretrained(
        name,
        revision=revision,
        dtype=torch.float16 if gpu else torch.float32,
        device_map={"": 0 if gpu else "cpu"},
    )
    if adapter is not None:
        model = PeftModel.from_pretrained(model, str(adapter))
    return model.eval()


def to_text(tokenizer, messages: list[dict[str, str]]) -> str:
    return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)


@torch.inference_mode()
def generate(model, tokenizer, texts: list[str], max_new_tokens: int) -> list[tuple[str, bool]]:
    """Return (answer, was it cut off) for each text. Always picks the likeliest token."""
    batch = tokenizer(texts, return_tensors="pt", padding=True, add_special_tokens=False)
    batch = batch.to(model.device)
    tokens = model.generate(
        **batch,
        max_new_tokens=max_new_tokens,
        do_sample=False,
        # The model's own defaults include sampling settings and a repetition penalty. The
        # penalty would push the model away from repeating the table names it has just read.
        temperature=None,
        top_p=None,
        top_k=None,
        repetition_penalty=1.0,
        pad_token_id=tokenizer.pad_token_id,
    )
    new = tokens[:, batch["input_ids"].shape[1] :]
    stops = model.generation_config.eos_token_id
    stops = set(stops if isinstance(stops, list) else [stops])
    return [
        (tokenizer.decode(row, skip_special_tokens=True), not stops & set(row.tolist()))
        for row in new
    ]
