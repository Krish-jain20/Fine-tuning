# Fine-tuning

Measuring how much QLoRA fine-tuning improves a small open model at turning questions into SQL.

**Status:** the first fine-tuned model is trained. Its test score: not measured yet.

On the validation set (538 questions), fine-tuning with LoRA rank 16 raised correct answers from
69.7% to 79.6%, a gain of 9.9 points (95% interval 4.6 to 13.8). Source:
[`results/finetuned/comparison.json`](results/finetuned/comparison.json).

| Qwen2.5-Coder 1.5B on the test set (1,034 questions) | Correct | 95% interval |
|---|---|---|
| Untrained, simple prompt | 65.2% | 57.3 to 73.7 |
| Untrained, strong prompt with six examples | 66.4% | 58.9 to 74.6 |

"Correct" means the query returns the right result. Source:
[`results/baseline/comparison.json`](results/baseline/comparison.json).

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

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## License

The files in `data/` are adapted from Spider and licensed under CC BY-SA 4.0. See
[`data/README.md`](data/README.md).
