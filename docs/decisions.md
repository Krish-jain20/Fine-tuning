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
