import { AccuracyChart } from "@/components/AccuracyChart";
import { Failures } from "@/components/Failures";
import { LossChart } from "@/components/LossChart";
import { Source } from "@/components/Source";
import { Workbench } from "@/components/Workbench";
import { Mosaic } from "@/components/Mosaic";
import { Race } from "@/components/Race";
import results from "@/data/results.json";
import { BASE_MODEL, count, file, MODEL, percent, points, REPO, SPIDER } from "@/lib/site";

const { test, outcomes, data, training, failures } = results;
const { accuracy, questions } = test;
const simple = percent(accuracy.untrained_simple.correct, questions);
const tuned = percent(accuracy.fine_tuned.correct, questions);
const strong = percent(accuracy.untrained_strong.correct, questions);
const range = ([low, high]: number[]) => `${points(low)} to ${points(high)}`;
const shown = failures.groups.reduce((sum, group) => sum + group.count, 0);

const PIPELINE = [
  {
    title: "Prepare the data",
    text: `Cleaned Spider, a public set of questions with SQL answers. Removed ${data.removed} training examples that were broken or repeated. Split it so that no database is in two parts: ${count(data.splits.train.examples)} questions for training, ${data.splits.validation.examples} for validation and ${count(data.splits.test.examples)} for the test.`,
    source: "results/data_report.json",
  },
  {
    title: "Measure the untrained model",
    text: `Ran every query on its real database and compared the results. A better prompt with six examples scored ${strong}, close to the simple prompt’s ${simple}.`,
    source: "results/baseline/comparison.json",
  },
  {
    title: "Fine-tune with QLoRA",
    text: `Trained ${(training.trainable_parameters / 1e6).toFixed(1)} million added weights and left the original model frozen. It took ${Math.round(training.minutes_since_last_start)} minutes on one free Kaggle ${training.gpu}, using ${training.peak_gpu_memory_gb} GB of its memory.`,
    source: "results/finetuned/rank16/training.json",
  },
  {
    title: "Test once",
    text: "Wrote the rules first, then ran the test set through the fine-tuned model a single time. Nothing was changed because of the score.",
    source: "results/final/report.json",
  },
  {
    title: "Publish",
    text: "Put the trained adapter on Hugging Face, and the code, data and every saved answer on GitHub.",
    source: "README.md",
  },
];

const CHOICES = [
  {
    title: "Split by database, not by question",
    why: "The test then measures what a user needs: correct SQL on tables the model has never seen.",
    cost: "With only 20 test databases, the intervals are wide.",
  },
  {
    title: "Score by running the SQL",
    why: "Two queries can look different and both be right, so comparing text would be unfair.",
    cost: "A wrong query sometimes returns the right rows by luck.",
  },
  {
    title: "Try a strong prompt too",
    why: "Beating only a weak prompt would make fine-tuning look better than it is.",
    cost: "No other prompts were tried, so a better one may exist.",
  },
  {
    title: "QLoRA instead of full training",
    why: "It stores the frozen model in 4 bits, so training fits easily on a free GPU.",
    cost: "The adapter was trained on the 4-bit model but tested on the 16-bit one, which differs slightly.",
  },
];

export type Look = "a" | "b" | "c";

export function SitePage({ look }: { look: Look }) {
  const title = (size: string) => (
    <h1
      className={`${size} leading-[1.04] font-[var(--title-weight)] tracking-[-0.025em] [font-stretch:var(--title-width)]`}
    >
      Small AI models often get SQL wrong. Training one helped.
    </h1>
  );
  const intro = (
    <p className="mt-5 max-w-[52ch] text-lg">
      People need answers from databases but can’t write SQL. I fine-tuned a small open model to
      write it for them. On {count(questions)} test questions, it went from {simple} right to{" "}
      <b>{tuned}</b>.
    </p>
  );
  return (
    <div className="mx-auto max-w-[76rem] px-4 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 py-4 text-[15px]">
        <span className="font-semibold">Text-to-SQL fine-tuning, by Krish</span>
        <nav aria-label="Project links" className="flex gap-5">
          <a className="link" href={REPO}>
            Code
          </a>
          <a className="link" href={MODEL}>
            Model
          </a>
        </nav>
      </header>

      <main>
        {look === "a" && (
          <div className="grid items-center gap-x-14 gap-y-10 pt-6 pb-14 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] lg:pt-10">
            <div>
              {title("max-w-[14ch] text-[2.4rem] sm:text-[3.4rem]")}
              {intro}
            </div>
            <Mosaic />
          </div>
        )}
        {look === "b" && (
          <div className="grid items-end gap-x-10 pt-4 pb-9 lg:grid-cols-2">
            {title("max-w-[30ch] text-[2.1rem] sm:text-[2.75rem]")}
            {intro}
          </div>
        )}
        {look === "c" && (
          <>
            <div className="grid items-end gap-x-14 gap-y-4 pt-6 pb-8 lg:grid-cols-[1.45fr_1fr] lg:pt-6">
              {title("max-w-[22ch] text-[2.6rem] sm:text-[3.5rem]")}
              {intro}
            </div>
            <div className="mb-16 ml-[calc(50%-50vw)] w-screen">
              <Race />
            </div>
          </>
        )}

        <Workbench layout={look === "b" ? "map" : "rail"} />

        <section aria-labelledby="results" className="mt-20 border-t-2 border-ink pt-8">
          <h2 id="results" className="section-title">
            Does it work?
          </h2>
          <p className="mt-3 max-w-[68ch]">
            Yes, by a modest amount. Compared question by question, fine-tuning gained{" "}
            <b>{points(test.gain_over_simple_prompt.value)} points</b> over the same prompt (95%
            interval {range(test.gain_over_simple_prompt.interval_95)}) and{" "}
            {points(test.gain_over_strong_prompt.value)} over the strong prompt (
            {range(test.gain_over_strong_prompt.interval_95)}). It fixed{" "}
            {test.gain_over_simple_prompt.fixed} answers and broke{" "}
            {test.gain_over_simple_prompt.broken}.
          </p>
          <div className="mt-8 grid gap-x-14 gap-y-12 lg:grid-cols-2">
            <div>
              <AccuracyChart />
              <p className="mt-4 max-w-[60ch] text-[15px]">
                The black lines are 95% intervals. They overlap because some databases are hard for
                every model. The question-by-question gains above are the fairer comparison.
              </p>
              <Source paths={["results/final/report.json"]} />
            </div>
            <div>
              <LossChart />
              <p className="mt-4 max-w-[60ch] text-[15px]">
                Validation loss was lowest at step 200, then rose while training loss kept falling.
                That is a sign of overfitting. The final weights were used anyway, as planned, and
                stopping earlier wasn’t tested.
              </p>
              <Source paths={["results/finetuned/rank16/training.json"]} />
            </div>
          </div>

          <h3 className="mt-12 text-xl font-bold">
            Fewer rejected queries, just as many wrong ones
          </h3>
          <p className="mt-2 max-w-[68ch]">
            After training, about half as many queries were rejected by the database. Queries that
            ran but gave the wrong result didn’t become rarer.
          </p>
          <div
            className="mt-4 overflow-x-auto"
            tabIndex={0}
            role="region"
            aria-label="Outcomes for each model"
          >
            <table className="w-full max-w-3xl border-collapse text-[15px] tabular-nums">
              <thead>
                <tr className="border-b-2 border-ink text-left">
                  <th scope="col" className="py-2 pr-4">
                    Model
                  </th>
                  <th scope="col" className="py-2 pr-4 text-right">
                    Right
                  </th>
                  <th scope="col" className="py-2 pr-4 text-right">
                    Wrong result
                  </th>
                  <th scope="col" className="py-2 text-right">
                    Rejected or no SQL
                  </th>
                </tr>
              </thead>
              <tbody>
                {(
                  [
                    ["Untrained, simple prompt", outcomes.untrained_simple],
                    ["Untrained, strong prompt", outcomes.untrained_strong],
                    ["Fine-tuned, simple prompt", outcomes.fine_tuned],
                  ] as const
                ).map(([name, row]) => (
                  <tr key={name} className="border-b border-line">
                    <th scope="row" className="py-2 pr-4 text-left font-normal">
                      {name}
                    </th>
                    <td className="py-2 pr-4 text-right">{row.correct}</td>
                    <td className="py-2 pr-4 text-right">{row.wrong_result}</td>
                    <td className="py-2 text-right">
                      {row.sql_error + row.timed_out + row.no_sql}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Source
            paths={[
              "results/baseline/simple_test.summary.json",
              "results/baseline/strong_test.summary.json",
              "results/final/simple_test.summary.json",
            ]}
          />
          <p className="mt-6 max-w-[68ch] text-[15px]">
            <b>LoRA ranks 8 and 32: not measured.</b> Only rank {training.rank} was trained, so
            another rank might do better.
          </p>
        </section>

        <section aria-labelledby="failures" className="mt-20 border-t-2 border-ink pt-8">
          <h2 id="failures" className="section-title">
            Where it fails
          </h2>
          <p className="mt-3 mb-6 max-w-[68ch]">
            The fine-tuned model got {failures.total} test questions wrong. These {shown} were drawn
            at random, then read and grouped by cause. With only {shown}, the group sizes are a
            rough guide.
          </p>
          <Failures />
          <Source paths={["results/final/failures.json"]} />
        </section>

        <section aria-labelledby="built" className="mt-20 border-t-2 border-ink pt-8">
          <h2 id="built" className="section-title">
            How I built it
          </h2>
          <ol className="mt-6">
            {PIPELINE.map((stage, index) => (
              <li
                key={stage.title}
                className="grid gap-x-10 gap-y-1 border-t border-line py-4 lg:grid-cols-[19rem_minmax(0,1fr)]"
              >
                <h3 className="flex gap-2.5 font-semibold">
                  <span className="font-mono">{index + 1}</span>
                  {stage.title}
                </h3>
                <p className="max-w-[68ch]">
                  {stage.text}{" "}
                  <a className="link text-[13px] text-muted" href={file(stage.source)}>
                    {stage.source}
                  </a>
                </p>
              </li>
            ))}
          </ol>

          <h3 className="mt-10 text-xl font-bold">Key choices, and what they cost</h3>
          <dl className="mt-4 grid gap-x-14 gap-y-6 md:grid-cols-2">
            {CHOICES.map((choice) => (
              <div key={choice.title}>
                <dt className="font-semibold">{choice.title}</dt>
                <dd className="mt-1 max-w-[60ch]">
                  {choice.why} <span className="text-muted">Cost: {choice.cost}</span>
                </dd>
              </div>
            ))}
          </dl>
          <p className="mt-6">
            <a className="link" href={file("docs/decisions.md")}>
              Read every decision and its reason
            </a>
          </p>

          <h3 className="mt-10 text-xl font-bold">Limits</h3>
          <ul className="mt-3 max-w-[68ch] list-disc space-y-1.5 pl-5">
            <li>
              Spider is well known, so the original model may have seen it before. Both versions
              start from that same knowledge.
            </li>
            <li>
              The model sees table definitions but no stored values, so it has to guess spellings
              such as “Cat” or “cat”.
            </li>
            <li>It was tested on English questions and SQLite only.</li>
            <li>This page replays saved answers. It can’t answer a new question yet.</li>
          </ul>

          <h3 className="mt-10 text-xl font-bold">Check it yourself</h3>
          <ul className="mt-3 space-y-1.5">
            <li>
              <a className="link" href={REPO}>
                Code, data and saved answers
              </a>{" "}
              on GitHub
            </li>
            <li>
              <a className="link" href={MODEL}>
                The fine-tuned adapter
              </a>
              , with a code example, on Hugging Face
            </li>
            <li>
              <a className="link" href={file("results/finetuned/rank16/training.json")}>
                The training log
              </a>
              , with its settings and every loss value
            </li>
          </ul>
        </section>
      </main>

      <footer className="mt-20 border-t border-line py-6 text-[13px] text-muted">
        Questions and database rows are adapted from{" "}
        <a className="link" href={SPIDER}>
          Spider
        </a>{" "}
        (Yu et al., 2018), under{" "}
        <a className="link" href="https://creativecommons.org/licenses/by-sa/4.0/">
          CC BY-SA 4.0
        </a>
        . The original model is{" "}
        <a className="link" href={BASE_MODEL}>
          Qwen2.5-Coder 1.5B Instruct
        </a>
        .
      </footer>
    </div>
  );
}
