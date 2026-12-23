# Decisions

Each entry says what was chosen, why, and what it costs. Numbers come from
[`results/data_report.json`](../results/data_report.json) unless another source is named.

## Step 1: Data

### Use Spider
Its questions cover many databases, so it can test whether a model reads a schema it has never seen.
It also ships the databases, which lets us run queries instead of comparing SQL text.
The license is CC BY-SA 4.0: we may change and share it if we give credit and keep the same license.
**Cost:** Spider is old and well known, so the base model may have seen it before. We can't rule that
out. Comparing the base and fine-tuned versions of the same model is still fair, because both start
from the same knowledge.

### Test on all 1,034 dev questions
A bigger test gives a smaller margin of error: at most about 3 points either way for 1,034 questions,
against about 6 points for 300. It is also the split other people report on.
Those are textbook estimates that treat questions as independent. Questions about one database are
related, so the real margin is somewhat wider.

### Split by database, not by question
If one database were in both training and test, the model could remember its table names. Holding out
whole databases measures what a user needs: correct SQL on a new schema.
The result is 126 training, 14 validation and 20 test databases.

### Pick validation databases at random, once
14 of the 140 training databases (10%) were drawn with seed 42. The draw was not repeated to get
nicer numbers. Joins, grouping and nested queries appear at similar rates in all three splits.
**Cost:** validation has 538 questions, a margin of about 4 points. If two LoRA ranks score closer
than that, we can't claim that one is better.

### Look for copies under another name
A different name doesn't prove a different database. We compare table and column names, ignoring case,
underscores and a final "s". Databases that share at least half of them must stay in one split.
This found one pair, `chinook_1` and `store_1` (73% shared). Both are in training. The next closest
pair shares 44%, so the cutoff of 50% does not divide a cluster of near-copies.

### Known limit: `pets_1` shares a table with training
The test database `pets_1` (42 questions, 4% of the test) has the same `Student` table, with the same
34 rows, as eight training databases: `activity_1`, `allergy_1`, `club_1`, `college_3`, `dorm_1`,
`game_1`, `restaurant_1` and `voter_2`. This is part of Spider's own design.
We keep them, because removing the eight would cost 610 training questions and make our split differ
from everyone else's. In step 5 we will also report the score without `pets_1`.

### Remove 12 training examples, and no test examples
- 3 queries don't run: one uses a table that doesn't exist, two have invalid `ORDER BY` syntax.
- 9 are exact repeats, which would give those examples double weight.

Every removed row and its reason is in [`data/removed.jsonl`](../data/removed.jsonl). All 1,034 test
queries run. A failing one would be reported, not dropped, because dropping hard test questions
quietly would raise the score.

### Keep queries that return no rows, and count them
238 training, 16 validation and 49 test queries run but return nothing. They are valid SQL, so they
stay. **Cost:** on those 49 test questions (5%), a wrong query that also returns nothing counts as
correct. We will report this next to the final score.

### Open databases read-only, with a time limit
Model-written SQL can be slow or destructive. The same function checks the data now and will run
model output later, so both follow the same rules.

## Step 2: Baseline

### Use Qwen2.5-Coder 1.5B Instruct
It is built for code, small enough for a free GPU, and licensed Apache 2.0.
The first plan was Qwen3.5 2B. It was dropped because Unsloth's
[guide](https://unsloth.ai/docs/models/qwen3.5/fine-tune) advises against 4-bit QLoRA on any Qwen3.5
model, and QLoRA is the method this project is about. Its newer layers also need extra packages to
run fast. `scripts/check_training.py` tests that QLoRA works with the chosen model on Kaggle's GPU.
**Cost:** the model is from 2024, so newer small models may start from a higher score.

### Score by running the SQL
Two queries can look different and both be right, so we compare results, not text. The rules:
- Row order counts only if the reference query orders its final result.
- Column order never counts, as in Spider's own scorer. Extra or missing columns are wrong.
- Repeated rows count. Decimals are compared to 6 places.
- An answer that isn't a SELECT, fails, or runs longer than 30 seconds is wrong.

As a check, the reference queries of all 1,572 validation and test questions were scored against
themselves, and all were marked correct.
**Cost:** a wrong query can return the right result by luck on this data. Spider's full test suite
uses many versions of each database to catch that; we use one. So our scores may be a little high,
for every model alike, and should not be compared directly with published ones.

### Test two prompts
- **Simple:** the schema and the question.
- **Strong:** the same message, plus clear rules and six solved examples.

A weak prompt would make fine-tuning look better than it is. The strong prompt shows how far the base
model gets without training. Both show the same schema text: column types and keys, but no
values from the tables. Fine-tuning will use the simple prompt.

### Write the prompts from training data only
The six examples were chosen by hand from six small training databases, to cover six kinds of query:
an aggregate, ordering, joins, grouping, `NOT IN` and `INTERSECT`. They were fixed before any model
run. A test checks that none comes from a validation or test database.
**Cost:** no other prompts were tried, so a better one may exist.

### Always take the most likely token
The same question then gives the same answer on the same setup. The model's default repetition
penalty is turned off, because correct SQL has to repeat names from the schema.

### Run in fp16, without 4-bit
The T4 has no hardware support for bf16. The base model and the fine-tuned one will both be scored
this way, so the only difference between them is the training.

### Result: about two thirds correct with either prompt
Numbers from [`results/baseline/comparison.json`](../results/baseline/comparison.json), with 95%
intervals.

| Split | Simple prompt | Strong prompt | Strong minus simple |
|---|---|---|---|
| Validation (538) | 69.7% | 66.4% | -3.3 points (-7.5 to +0.9) |
| Test (1,034) | 65.2% (57.2 to 73.7) | 66.4% (58.9 to 74.6) | +1.3 points (-2.2 to +4.8) |

- **The strong prompt gave no clear gain.** It scored a little lower on validation and a little higher
  on test, and both intervals include zero. We won't rewrite it now that we have seen test scores.
- **Fine-tuning must beat both prompts on the test set.** The higher one is 66.4%.
- **The most common SQL error is a column that doesn't exist** in the tables used. That is a clear
  thing for training to improve.
- **The intervals are wide** because they redraw whole databases, not single questions, and the test
  has only 20. Step 1 estimated about 3 points by treating questions as independent. Comparing two
  models on the same questions gives a narrower interval, so that is what we will report.

The Kaggle run was interrupted once and continued. All 3,144 answers are there, once each, and the
prompts match the code. Scoring them again on another machine gave the same number correct. Three
wrong answers moved from "SQL error" to "wrong result", because SQLite versions treat those invalid
queries differently.

### QLoRA works on Kaggle's GPU
Ten training steps on four examples brought the loss from 2.30 to 0.29, using 3.8 GB of the T4's
memory ([`results/training_check.json`](../results/training_check.json)). This shows that training
runs, not that it helps: the model was only repeating the same four examples.

## Step 3: Training

### QLoRA: train small add-on weights over a compressed model
LoRA freezes the model and trains two small matrices beside each linear layer. QLoRA also stores the
frozen part in 4 bits, so it needs far less memory. The result is a small adapter file, not a new
copy of the model. The added matrices stay in full precision, because fp16 loses very small updates.
**Cost:** the adapter is trained over the 4-bit model but scored over the fp16 one. The two differ
slightly, but this keeps the comparison with the baseline fair.

### Learn only from the SQL
The loss counts the answer and ignores the prompt, so the model isn't trained to write schemas.
Training uses the same code as evaluation to build the prompt. The reference SQL is put in one style:
single spaces and no final semicolon. All 6,988 training and validation queries still return the same
result after that change.

### Never cut an example short
The training library cuts examples at 1,024 tokens unless told otherwise. That would remove the SQL
itself from the largest schemas, without an error. The limit is off; the longest prompt is 2,098 tokens.

### Settings
| Setting | Value | Why |
|---|---|---|
| Passes over the data | 2 | Spider often asks one question in two wordings, so more passes risk memorizing |
| Examples per update | 16 | The paper's size for those models. 4 at a time, added up over 4 rounds, to fit in memory |
| Learning rate | 0.0002, falling to 0 | What the [QLoRA paper](https://arxiv.org/abs/2305.14314) used for its smaller models, 7B and 13B |
| LoRA rank | 16 first | The middle of the three ranks we compare in step 4 |
| LoRA alpha | 2 x rank | Keeps the update's strength equal, so step 4 changes only the rank |
| Layers | All linear layers | What the QLoRA paper recommends |

These are common starting values, not tuned ones. We use the weights from the end of training and do
not pick the best checkpoint. **Cost:** other settings might score higher.

### Continue after an interruption
A checkpoint is saved every 100 steps with the optimizer's state, and the same command continues from
it. In a test with a tiny model, a run that was killed and resumed ended at the same validation loss
as one that wasn't, to four decimals. The weights were very close but not identical.

### Result: rank 16 fixes more than it breaks
Validation scores from [`results/finetuned/comparison.json`](../results/finetuned/comparison.json),
with 95% intervals. The test set has not been used.

| Model | Correct on validation (538) | Gain from fine-tuning |
|---|---|---|
| Untrained, simple prompt | 69.7% | +9.9 points (4.6 to 13.8) |
| Untrained, strong prompt | 66.4% | +13.2 points (8.8 to 17.7) |
| **Fine-tuned, rank 16** | **79.6%** | |

- **It beats both prompts**, and neither interval includes zero. Against the simple prompt it fixed 75
  answers and broke 22.
- **Most of the gain is fewer SQL errors:** 87 down to 28. Queries that run but return the wrong
  result did not improve: 76 before, 82 after.
- **There are signs of overfitting.** The validation loss was lowest at step 200 (0.165), rose to
  0.234 at step 500 and ended at 0.184, while the training loss kept falling. That loss measures how
  closely the wording matches, not whether the result is right, so we don't know yet if stopping
  earlier would score better. We keep the settings fixed so that step 4 compares ranks fairly.

Training took 114 minutes on one T4 and 5.9 GB of its memory
([`training.json`](../results/finetuned/rank16/training.json)).

## Step 4: Rank comparison skipped

The plan was to compare LoRA ranks 8, 16 and 32. Krish chose to skip it, to save 4 to 5 hours of GPU
time, and to test rank 16. **Cost:** 16 is a common middle value, not one we showed to be best, and
another rank might score higher. If ranks are compared later, use the validation set only and leave
the final test result as it is.

## Step 5: Final test

### Test one model, once
These rules were written before the test was run:
- The rank 16 model answers all 1,034 test questions once, with the simple prompt it was trained on.
- It is compared, question by question, with the untrained model using the simple prompt (the effect
  of training alone) and using the strong prompt (the best we got without training).
- Nothing is changed because of the result: not the model, the prompts or the scoring.
- We also report the score without `pets_1`, which shares a table with training databases, and the 49
  questions whose correct answer is empty.

The notebook checks the model file's fingerprint, so the tested model is the one that was validated.
Intervals come from redrawing whole databases 10,000 times.

### Result: a real gain of 7 points
Numbers from [`results/final/report.json`](../results/final/report.json), with 95% intervals.

| Model | Correct on the test (1,034) | Without `pets_1` (992) |
|---|---|---|
| Untrained, simple prompt | 65.2% (57.2 to 73.7) | 65.5% |
| Untrained, strong prompt | 66.4% (58.9 to 74.6) | 66.6% |
| **Fine-tuned** | **72.1% (63.0 to 82.2)** | **72.9%** |

| Gain from fine-tuning | Points | Fixed | Broken |
|---|---|---|---|
| Over the simple prompt | +7.0 (3.1 to 11.6) | 137 | 65 |
| Over the strong prompt | +5.7 (0.9 to 11.0) | 144 | 85 |

- **The gain is more than chance.** The three scores have overlapping intervals, but that is the wrong
  comparison: some databases are hard for every model. Comparing the same questions removes that, and
  both gains stay above zero.
- **The lead over the strong prompt is less certain.** Its interval starts just above zero.
- **The shared `pets_1` table didn't inflate the score.** Without it the score is slightly higher.
- **The gain is smaller than on validation** (9.9 points).
- **Fewer broken queries, but not fewer wrong ones.** SQL errors fell from 155 to 77. Queries that run
  and return the wrong result went from 204 to 211.
- **Empty answers:** of the 49 questions whose correct answer is empty, 40 were marked correct (42 and
  39 for the untrained prompts). Some of those may be right by luck.

### What the failures show
We read 20 failures drawn at random: [`failures.md`](failures.md). Seven use a column that isn't in the
table, five guess a stored value the prompt doesn't show, four miss part of the question, and four have a
debatable question or reference. So a perfect score isn't realistic on this test.
Showing the model a few stored values is the most promising next step. We haven't tried it: this test
set is now used, so a new version should be judged on data it hasn't touched.

## Step 6: Publish the model

### Publish only the adapter
The adapter is the part we trained, and it is small. Anyone can load it on top of the original model.
The upload checks the file's fingerprint, so the published model is the one that took the final test.

### Build the model card from the results files
A script fills in every score, so the card can't disagree with `results/`. A test checks that the code
example builds the same prompt as training did, because other wording could lower the accuracy.

### License: Apache 2.0, with credit to Spider
This is the base model's license. The training data is CC BY-SA 4.0. Whether that license reaches a
model trained on the data is not settled, so the card names the data and its license openly.

### Upload as private first
Krish reads the page and then makes it public, because a published mistake can be copied right away.

### Published
The adapter is public at
[krishjain2020/qwen2.5-coder-1.5b-text-to-sql-lora](https://huggingface.co/krishjain2020/qwen2.5-coder-1.5b-text-to-sql-lora).
We checked that its file has the same fingerprint as the model that took the final test.

## Step 8: Website

Built before step 7. Free Hugging Face accounts can host the live demo only once they are more than
30 days old, and this one was created on 23 December 2026.

### Replay saved answers, and say so
The demo shows both models' real answers from the final test, labelled "Recorded". The question box
searches those questions. **Cost:** visitors can't ask a new question until the live demo exists.

### Show every question of three test databases
`concert_singer`, `tvshow` and `world_1` were chosen because anyone understands their subject and they
have few tables. All 227 questions are included, so failures aren't hidden, and each list of
suggestions has one that the fine-tuned model gets wrong. On these, fine-tuning raised the score from
126 to 146 correct (8.8 points, against 7.0 on the whole test). The page shows the score of the chosen
database.

### Keep every number tied to `results/`
`scripts/build_site_data.py` copies the numbers and answers into `site/data/`. It runs each saved query
again to get its rows, and stops if any outcome differs from the saved score. A test checks that the
site's data still matches `results/`.

### Light up the columns a query uses
For a query that runs, SQLite itself reports which columns it reads. A rejected query has no such
report, so its text is matched against the schema, and a column that doesn't exist is shown in the
table where the model expected it.

### Open with every test question at once
The first picture is a grid of 1,034 squares, one per test question. It shows the 137 answers training
fixed and also the 65 it broke, which a single percentage hides.

### Pick the head-to-head questions by a rule
Both models answer 12 questions in turn: every 19th of the 227 recorded ones. Choosing them by hand
would let us show only good ones. The score is 6 against 8. **Cost:** 12 questions are too few to
measure anything, so the page's claims rest on the full test.

### Use motion to explain, and one borrowed component
SQL appears line by line, lines connect the columns a query joins, and charts draw when they scroll
into view. Visitors who ask for reduced motion see the final state. The animations use Motion. The
rolling score is CountUp from React Bits, whose license allows use in a website but not resale. The
design rules follow [unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky (CC BY 4.0).

### Host on GitHub Pages
It is free for a public repository, needs no card, and keeps the site beside the code.
