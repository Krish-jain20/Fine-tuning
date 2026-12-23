"""Ask the fine-tuned model one question. This is the code example in the model card."""

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
REVISION = "2e1fd397ee46e1388853d2af2c993145b0f1098a"
ADAPTER = "REPO_ID"

schema = """\
CREATE TABLE shop (
  shop_id integer,
  name text,
  city text,
  PRIMARY KEY (shop_id)
);

CREATE TABLE sale (
  sale_id integer,
  shop_id integer,
  amount real,
  PRIMARY KEY (sale_id),
  FOREIGN KEY (shop_id) REFERENCES shop (shop_id)
);"""
question = "What is the total sales amount for each shop name?"

# Use this exact wording: it is what the model was trained on.
messages = [
    {"role": "system", "content": "You write SQLite queries."},
    {
        "role": "user",
        "content": f"Database schema:\n{schema}\n\nQuestion: {question}\n\nWrite the SQLite query.",
    },
]

gpu = torch.cuda.is_available()
tokenizer = AutoTokenizer.from_pretrained(BASE, revision=REVISION)
model = AutoModelForCausalLM.from_pretrained(
    BASE,
    revision=REVISION,
    dtype=torch.float16 if gpu else torch.float32,
    device_map={"": 0 if gpu else "cpu"},
)
model = PeftModel.from_pretrained(model, ADAPTER).eval()

text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
inputs = tokenizer(text, return_tensors="pt", add_special_tokens=False).to(model.device)
# SQL has to repeat table names, so turn off the base model's repetition penalty.
output = model.generate(**inputs, max_new_tokens=256, do_sample=False, repetition_penalty=1.0)
print(tokenizer.decode(output[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True))
