"use client";

import { motion } from "motion/react";
import { EASE, SEQUENCE } from "@/lib/motion";
import { file } from "@/lib/site";
import { MODELS, type Answer, type ModelName, type Run } from "@/lib/types";
import { ResultTable } from "./ResultTable";
import { Mark } from "./Schema";
import { Sql } from "./Sql";

export const LAST_STEP = 4;

/** The recorded run, one step at a time. A step is shown only once `step` reaches it. */
export function Trace({ run, tableCount, step }: { run: Run; tableCount: number; step: number }) {
  const wrong = run.base.outcome !== "correct" || run.tuned.outcome !== "correct";
  return (
    <ol className="border-t-2 border-ink">
      <Step number={1} title="The question and tables go in" shown={step >= 1}>
        <p className="max-w-[65ch] text-[15px]">
          Both models got the same prompt: “{run.question}” and the definitions of all {tableCount}{" "}
          tables. They saw column names and types, but none of the stored values.
        </p>
      </Step>
      <Step number={2} title="Each model writes SQL" shown={step >= 2}>
        <Pair
          run={run}
          render={(answer) =>
            answer.sql ? (
              <Sql sql={answer.sql} missing={answer.missing?.column} />
            ) : (
              <p className="text-[15px]">The answer contained no SQL.</p>
            )
          }
        />
      </Step>
      <Step number={3} title="The database runs it" shown={step >= 3}>
        <Pair
          run={run}
          render={(answer, model) =>
            answer.error ? (
              <p className="border-l-4 border-wrong bg-wrong-wash px-3 py-2 font-mono text-[13px] break-words">
                {answer.error}
              </p>
            ) : answer.result ? (
              <ResultTable
                result={answer.result}
                label={`Rows from the ${model.toLowerCase()} model`}
              />
            ) : (
              <p className="text-[15px]">There was nothing to run.</p>
            )
          }
        />
      </Step>
      <Step number={4} title="The result is checked" shown={step >= 4}>
        <Pair run={run} render={(answer) => <Verdict answer={answer} />} />
        {wrong && (
          <details className="mt-4 border border-line bg-surface">
            <summary className="cursor-pointer px-3 py-2 text-[15px] font-semibold">
              See the reference query and its result
            </summary>
            <div className="space-y-3 border-t border-line p-3">
              <Sql sql={run.reference.sql} />
              <ResultTable result={run.reference.result} label="Rows the reference returns" />
            </div>
          </details>
        )}
        <p className="mt-4 text-[13px] text-muted">
          Question {run.id}. Saved answers:{" "}
          <a className="link" href={file("results/baseline/simple_test.scores.jsonl")}>
            untrained
          </a>
          ,{" "}
          <a className="link" href={file("results/final/simple_test.scores.jsonl")}>
            fine-tuned
          </a>
          .
        </p>
      </Step>
    </ol>
  );
}

function Step({
  number,
  title,
  shown,
  children,
}: {
  number: number;
  title: string;
  shown: boolean;
  children: React.ReactNode;
}) {
  return (
    <li className="border-b border-line py-5">
      <h3 className={`mb-3 flex gap-2.5 font-semibold ${shown ? "" : "text-muted"}`}>
        <span className="font-mono">{number}</span>
        {title}
      </h3>
      {/* Hidden steps keep their space, so the page doesn't jump while a run plays. */}
      <motion.div
        initial={false}
        variants={{ off: { opacity: 0, transition: { duration: 0 } }, on: { opacity: 1 } }}
        animate={shown ? "on" : "off"}
        transition={{ duration: 0.2 }}
        inert={!shown}
      >
        {children}
      </motion.div>
    </li>
  );
}

function Pair({
  run,
  render,
}: {
  run: Run;
  render: (answer: Answer, model: string) => React.ReactNode;
}) {
  return (
    <div className="grid gap-5 md:grid-cols-2">
      {(Object.keys(MODELS) as ModelName[]).map((name) => (
        <motion.div key={name} className="min-w-0" variants={SEQUENCE}>
          <p className="mb-2 flex items-center gap-1.5 text-[13px] font-semibold">
            <Mark model={name} /> {MODELS[name].label}
          </p>
          {render(run[name], MODELS[name].label)}
        </motion.div>
      ))}
    </div>
  );
}

const REASONS: Record<Answer["outcome"], string> = {
  correct: "It returns the same result as the reference query.",
  wrong_result: "It runs, but returns a different result from the reference query.",
  sql_error: "The database rejected the query, so there is no result.",
  timed_out: "The query took longer than 30 seconds.",
  no_sql: "There was no query to run.",
};

function Verdict({ answer }: { answer: Answer }) {
  const right = answer.outcome === "correct";
  return (
    <div>
      <p className="text-xl">
        <VerdictWord right={right} />
      </p>
      <p className="text-[15px]">{REASONS[answer.outcome]}</p>
    </div>
  );
}

function VerdictWord({ right }: { right: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 font-bold ${right ? "text-correct" : "text-wrong"}`}
    >
      <svg viewBox="0 0 16 16" className="size-[0.8em]" aria-hidden>
        <motion.path
          variants={{
            off: { pathLength: 0, transition: { duration: 0 } },
            on: { pathLength: 1, transition: { duration: 0.35, ease: EASE } },
          }}
          d={right ? "M2 8.5 6 12.5 14 3.5" : "M3 3 13 13M13 3 3 13"}
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
        />
      </svg>
      {right ? "Right" : "Wrong"}
    </span>
  );
}

/** Both verdicts beside the question, so the outcome is visible without scrolling. */
export function Outcome({ run, shown }: { run: Run; shown: boolean }) {
  return (
    <p
      className={`mt-3 flex flex-wrap items-center gap-x-6 gap-y-1 transition-opacity duration-200 ${shown ? "" : "opacity-0"}`}
      inert={!shown}
    >
      {(Object.keys(MODELS) as ModelName[]).map((name) => (
        <span key={name} className="flex items-center gap-1.5">
          <Mark model={name} /> {MODELS[name].label}:{" "}
          <VerdictWord right={run[name].outcome === "correct"} />
        </span>
      ))}
      <a className="link" href="#how">
        See each step
      </a>
    </p>
  );
}
