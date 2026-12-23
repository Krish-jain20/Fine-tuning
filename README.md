# Fine-tuning

Measuring how much QLoRA fine-tuning improves a small open model at turning questions into SQL.

**Status:** the data is ready. No model has been tested or trained yet.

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

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## License

The files in `data/` are adapted from Spider and licensed under CC BY-SA 4.0. See
[`data/README.md`](data/README.md).
