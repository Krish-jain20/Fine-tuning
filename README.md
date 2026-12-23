# Fine-tuning

Measuring how much QLoRA fine-tuning improves a small open model at turning questions into SQL.

**Status:** the data and the baseline code are ready. Baseline scores: not measured yet.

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
```

Scoring needs no GPU, so anyone can re-check the saved answers.

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## License

The files in `data/` are adapted from Spider and licensed under CC BY-SA 4.0. See
[`data/README.md`](data/README.md).
