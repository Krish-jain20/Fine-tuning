"use client";

import { motion, MotionConfig, useInView, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import firstRuns from "@/data/runs/concert_singer.json";
import results from "@/data/results.json";
import { EASE } from "@/lib/motion";
import { MODELS, type Runs } from "@/lib/types";
import { QuestionBox } from "./QuestionBox";
import { Schema } from "./Schema";
import { LAST_STEP, Outcome, Trace } from "./Trace";

const STEP_MS = 420;

// The first database is part of the page. The others load when someone picks them.
const LOADERS: Record<string, () => Promise<unknown>> = {
  concert_singer: async () => firstRuns,
  tvshow: async () => (await import("@/data/runs/tvshow.json")).default,
  world_1: async () => (await import("@/data/runs/world_1.json")).default,
};

export function Workbench({ layout = "rail" }: { layout?: "rail" | "map" }) {
  const [runs, setRuns] = useState(firstRuns as unknown as Runs);
  const [questionId, setQuestionId] = useState(results.demo[0].suggested[0]);
  const [step, setStep] = useState(LAST_STEP);
  const [loading, setLoading] = useState<string | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const wanted = useRef(runs.id);
  const reduceMotion = useReducedMotion();
  const grid = useRef<HTMLDivElement>(null);
  const seen = useInView(grid, { once: true, amount: 0.25 });

  const database = results.demo.find((entry) => entry.id === runs.id)!;
  const map = layout === "map";
  const run = runs.questions.find((question) => question.id === questionId)!;

  // Play the first run when it comes into view. Without scripts it is simply shown finished.
  useEffect(() => {
    if (seen && !reduceMotion) setStep(1);
  }, [seen, reduceMotion]);

  useEffect(() => {
    if (step >= LAST_STEP) return;
    const timer = setTimeout(() => setStep(step + 1), STEP_MS);
    return () => clearTimeout(timer);
  }, [step]);

  function play(id: string, from: Runs = runs) {
    const next = from.questions.find((question) => question.id === id)!;
    const verdict = (correct: boolean) => (correct ? "right" : "wrong");
    setQuestionId(id);
    setStep(reduceMotion ? LAST_STEP : 1);
    setAnnouncement(
      `${next.question} ${MODELS.base.label}: ${verdict(next.base.outcome === "correct")}. ` +
        `${MODELS.tuned.label}: ${verdict(next.tuned.outcome === "correct")}.`,
    );
  }

  async function choose(id: string) {
    wanted.current = id;
    setFailed(null);
    setLoading(id);
    try {
      const next = (await LOADERS[id]()) as Runs;
      if (wanted.current !== id) return;
      setRuns(next);
      play(results.demo.find((entry) => entry.id === id)!.suggested[0], next);
    } catch {
      if (wanted.current === id) setFailed(id);
    }
    if (wanted.current === id) setLoading(null);
  }

  return (
    <MotionConfig reducedMotion="user">
      <div
        ref={grid}
        className={`grid gap-x-10 gap-y-8 ${map ? "lg:grid-cols-[25rem_minmax(0,1fr)]" : "lg:grid-cols-[19rem_minmax(0,1fr)] lg:grid-rows-[auto_1fr]"}`}
      >
        <section
          aria-label="Recorded demo"
          className={`min-w-0 ${map ? "" : "lg:col-start-2 lg:row-start-1"}`}
        >
          <fieldset className="mb-5">
            <legend className="mb-1.5 font-semibold">Database</legend>
            <div className="grid overflow-hidden rounded-card border border-line-strong bg-surface sm:grid-cols-3">
              {results.demo.map((entry) => {
                const checked = (loading ?? runs.id) === entry.id;
                return (
                  <label
                    key={entry.id}
                    className={`relative cursor-pointer px-3 py-2 transition-colors duration-200 has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-tuned-model ${checked ? "text-on-ink" : "hover:bg-page"}`}
                  >
                    <input
                      type="radio"
                      name="database"
                      className="sr-only"
                      checked={checked}
                      onChange={() => choose(entry.id)}
                    />
                    {checked && (
                      <motion.span
                        layoutId="chosen-database"
                        className="absolute inset-0 bg-ink"
                        transition={{ duration: 0.35, ease: EASE }}
                      />
                    )}
                    <span className="relative block font-semibold">{entry.title}</span>
                    <span
                      className={`relative block text-[13px] ${checked ? "text-on-ink/80" : "text-muted"}`}
                    >
                      {loading === entry.id ? (
                        "Loading…"
                      ) : (
                        <span className={map ? "lg:hidden" : ""}>{entry.about}</span>
                      )}
                    </span>
                  </label>
                );
              })}
            </div>
            {failed && (
              <p role="alert" className="mt-2 text-[15px] text-wrong">
                That database didn’t load.{" "}
                <button
                  type="button"
                  className="link cursor-pointer"
                  onClick={() => choose(failed)}
                >
                  Try again
                </button>
              </p>
            )}
          </fieldset>

          <QuestionBox key={runs.id} questions={runs.questions} selected={run} onRun={play} />
          <Outcome run={run} shown={step >= LAST_STEP} />

          <p className="mt-5 mb-1.5 text-[15px] text-muted">Or pick one of these:</p>
          <ul className="space-y-1">
            {database.suggested.map((id) => (
              <li key={id}>
                <button
                  type="button"
                  aria-pressed={id === questionId}
                  onClick={() => play(id)}
                  className={`link cursor-pointer py-0.5 text-left text-[15px] leading-snug ${id === questionId ? "font-semibold" : ""}`}
                >
                  {runs.questions.find((question) => question.id === id)!.question}
                </button>
              </li>
            ))}
          </ul>

          <p className="mt-5 max-w-[68ch] border-l-4 border-lit pl-3 text-[15px]">
            <b>Recorded.</b> These are the models’ real answers from the final test, not a live
            model. On this database’s {database.questions} questions, the untrained model got{" "}
            {database.correct.untrained_simple} right and the fine-tuned one{" "}
            {database.correct.fine_tuned}.
          </p>
        </section>

        <aside
          aria-label="Tables in this database"
          tabIndex={0}
          className={`min-w-0 ${map ? "map-ground rounded-card border border-line p-4 sm:p-6" : "lg:sticky lg:top-4 lg:col-start-1 lg:row-span-2 lg:row-start-1 lg:max-h-[calc(100dvh-2rem)] lg:self-start lg:overflow-y-auto"}`}
        >
          <h2 className="sr-only">Tables in this database</h2>
          <Schema
            layout={layout}
            tables={runs.tables}
            answers={step >= 2 ? { base: run.base, tuned: run.tuned } : null}
          />
        </aside>

        <section
          aria-labelledby="how"
          className={`min-w-0 ${map ? "mt-6 lg:col-span-2" : "lg:col-start-2 lg:row-start-2"}`}
        >
          <h2 id="how" className="section-title mb-4">
            How it works, on this question
          </h2>
          <Trace key={run.id} run={run} tableCount={runs.tables.length} step={step} />
          <p className="sr-only" role="status">
            {announcement}
          </p>
        </section>
      </div>
    </MotionConfig>
  );
}
