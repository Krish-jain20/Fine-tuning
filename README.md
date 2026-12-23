# Fine-tuning

Measuring how much QLoRA fine-tuning improves a small open model at turning questions into SQL.

**Model:** [on Hugging Face](https://huggingface.co/krishjain2020/qwen2.5-coder-1.5b-text-to-sql-lora), with a code example.

**Result:** on 1,034 test questions on 20 databases kept out of training, the fine-tuned model answered
72.1% correctly, up from 65.2% before training. The gain is 7.0 points (95% interval 3.1 to 11.6).

| Qwen2.5-Coder 1.5B on the test set | Correct | 95% interval |
|---|---|---|
| Untrained, simple prompt | 65.2% | 57.2 to 73.7 |
| Untrained, strong prompt with six examples | 66.4% | 58.9 to 74.6 |
| **Fine-tuned with QLoRA, rank 16** | **72.1%** | 63.0 to 82.2 |

"Correct" means the query returns the right result. Compared question by question, the fine-tuned
model also beats the strong prompt, by 5.7 points (0.9 to 11.0). Source:
[`results/final/report.json`](results/final/report.json).

**Limits:** only LoRA rank 16 was trained, so another rank might do better. The base model may have
seen Spider before we trained it. [20 random failures, explained](docs/failures.md) shows where the
fine-tuned model still goes wrong.

## Data

| Split | Questions | Databases |
|---|---|---|
| Train | 6,450 | 126 |
| Validation | 538 | 14 |
| Test | 1,034 | 20 |

No database is in two splits. Source: [`results/data_report.json`](results/data_report.json).
The reasons behind each choice are in [`docs/decisions.md`](docs/decisions.md).

## Rebuild the data

Needs Python 3.11 or later, about 700 MB of disk space and no GPU.

```bash
python -m scripts.download_spider
python -m scripts.prepare_data --spider raw/spider_data
```

## Measure the baseline

Needs a GPU. [`notebooks/02_baseline.ipynb`](notebooks/02_baseline.ipynb) runs everything on a free
Kaggle GPU: open Kaggle, create a notebook, choose **File > Import Notebook** and give it this file.

To run one part yourself, after rebuilding the data:

```bash
pip install -r requirements-gpu.txt   # also needs PyTorch
python -m scripts.run_model --split validation --prompt simple
python -m scripts.score_answers results/baseline/simple_validation.answers.jsonl
python -m scripts.compare_prompts   # after all four runs
```

Scoring needs no GPU, so anyone can re-check the saved answers.

## Fine-tune

[`notebooks/03_train.ipynb`](notebooks/03_train.ipynb) trains one LoRA rank on a free Kaggle GPU and
scores it on the validation set. To run it yourself:

```bash
python -m scripts.train --rank 16   # run it again to continue after an interruption
python -m scripts.run_model --split validation --prompt simple \
    --adapter runs/rank16/adapter --out results/finetuned/rank16
python -m scripts.score_answers results/finetuned/rank16/simple_validation.answers.jsonl
python -m scripts.compare_ranks
```

## Run the final test

[`notebooks/05_final_test.ipynb`](notebooks/05_final_test.ipynb) scores the fine-tuned model on the
test set and writes `results/final/report.json`.

## Publish the model

[`notebooks/06_publish.ipynb`](notebooks/06_publish.ipynb) uploads the adapter and its model card to
Hugging Face. [`examples/ask.py`](examples/ask.py) shows how to use it.

## Website

[`site/`](site) is one page that replays both models' saved answers and shows the results. It needs
Node.js 22 and no GPU.

```bash
python -m scripts.build_site_data   # after a change in results/; needs the databases
cd site && npm ci && npm run dev
```

A push to `main` that changes `site/` publishes it with GitHub Pages.

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## License

The files in `data/` and `site/data/runs/` are adapted from Spider and licensed under CC BY-SA 4.0. See
[`data/README.md`](data/README.md).
