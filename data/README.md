# Data

| File | Contents |
|---|---|
| `train.jsonl`, `validation.jsonl`, `test.jsonl` | One question per line: `id`, `db_id`, `question`, `query` |
| `removed.jsonl` | Training examples that were removed, with the reason |
| `databases.json` | Split, file hash, tables and columns of each database |

`id` gives the position in the original file, so `train-00012` is row 12 of `train_spider.json`,
counting from 0.

## Source and license

Adapted from [Spider](https://yale-lily.github.io/spider) by Yu et al.,
[EMNLP 2018](https://aclanthology.org/D18-1425), licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The files in this folder are shared
under the same license.

Changes: 12 training examples were removed, about 10% of the training databases became a validation
split, spaces around questions and queries were trimmed, and only the fields above were kept.
