"use client";

import { AnimatePresence, motion, useInView } from "motion/react";
import { useEffect, useRef, useState } from "react";
import sample from "@/data/head_to_head.json";
import { APPEAR, EASE, SEQUENCE } from "@/lib/motion";
import { tokenize } from "@/lib/sql";
import type { Answer, ModelName, Run } from "@/lib/types";

const ROUNDS = sample.questions as unknown as Run[];
const ROUND_MS = 2600;
const VERDICT_MS = 1100;

const LANES: { model: ModelName; label: string; className: string }[] = [
  { model: "base", label: "Untrained", className: "bg-base-field text-on-base-field" },
  { model: "tuned", label: "Fine-tuned", className: "bg-tuned-field text-on-tuned-field" },
];

/** Both models answer the same recorded questions, one after another, and the score adds up. */
export function HeadToHead() {
  const [round, setRound] = useState(0);
  const [judged, setJudged] = useState(false);
  const [playing, setPlaying] = useState(false);
  const lanes = useRef<HTMLDivElement>(null);
  const seen = useInView(lanes, { once: true, amount: 0.4 });
  const last = ROUNDS.length - 1;
  const finished = round === last && judged;

  // Start when the lanes scroll into view, or show the final score if motion is unwelcome.
  useEffect(() => {
    if (!seen) return;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setRound(last);
      setJudged(true);
    } else {
      setPlaying(true);
    }
  }, [seen, last]);

  useEffect(() => {
    if (!playing) return;
    if (!judged) {
      const timer = setTimeout(() => setJudged(true), VERDICT_MS);
      return () => clearTimeout(timer);
    }
    if (round === last) {
      setPlaying(false);
      return;
    }
    const timer = setTimeout(() => {
      setRound(round + 1);
      setJudged(false);
    }, ROUND_MS - VERDICT_MS);
    return () => clearTimeout(timer);
  }, [playing, judged, round, last]);

  function toggle() {
    if (finished) {
      setRound(0);
      setJudged(false);
    }
    setPlaying(!playing);
  }

  const run = ROUNDS[round];
  return (
    <section aria-labelledby="head-to-head">
      <div className="mx-auto max-w-[76rem] px-4 pb-7 sm:px-6">
        <h2 id="head-to-head" className="section-title">
          Same questions, head to head
        </h2>
        <p className="mt-2 max-w-[62ch]">
          Watch both models answer {ROUNDS.length} of the test questions. These are every{" "}
          {sample.every}th of the {sample.recorded} recorded questions, so nobody picked the good
          ones.
        </p>
      </div>
      <div className="mx-auto flex max-w-[76rem] flex-wrap items-center justify-between gap-x-8 gap-y-3 px-4 pb-5 sm:px-6">
        <div className="min-w-0 flex-1 basis-80">
          <p className="text-[13px] text-muted">
            Question {round + 1} of {ROUNDS.length}, recorded
          </p>
          <AnimatePresence mode="wait" initial={false}>
            <motion.p
              key={run.id}
              className="min-h-[2lh] text-xl leading-snug font-bold sm:min-h-[1lh]"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, transition: { duration: 0.1 } }}
              transition={{ duration: 0.3, ease: EASE }}
            >
              {run.question}
            </motion.p>
          </AnimatePresence>
        </div>
        <button
          type="button"
          onClick={toggle}
          className="min-h-11 cursor-pointer rounded-card bg-ink px-5 font-semibold text-on-ink transition-colors duration-150 hover:bg-tuned-model"
        >
          {playing ? "Pause" : finished ? "Play again" : "Play"}
        </button>
      </div>
      <div ref={lanes} className="grid md:grid-cols-2">
        {LANES.map((lane, index) => (
          <div key={lane.model} className={`${lane.className} min-w-0`}>
            <div
              className={`px-4 py-7 sm:px-6 md:max-w-[38rem] md:py-9 ${index === 0 ? "md:ml-auto md:pr-10" : "md:pl-10"}`}
            >
              <div className="flex items-start justify-between gap-4">
                <h3 className="text-2xl font-extrabold">{lane.label}</h3>
                <p className="text-5xl leading-none font-extrabold tabular-nums">
                  {
                    ROUNDS.slice(0, judged ? round + 1 : round).filter(
                      (question) => question[lane.model].outcome === "correct",
                    ).length
                  }
                  <span className="text-xl font-semibold"> right</span>
                </p>
              </div>
              <Tally model={lane.model} done={judged ? round + 1 : round} />
              <Verdict answer={run[lane.model]} shown={judged} />
              <motion.div
                key={run.id}
                initial="off"
                animate="on"
                variants={SEQUENCE}
                className="mt-3 min-h-64 lg:min-h-52"
              >
                <Query answer={run[lane.model]} />
              </motion.div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

function Query({ answer }: { answer: Answer }) {
  const lines = tokenize(answer.sql ?? "")
    .map((token) => token.text)
    .join("")
    .split("\n");
  return (
    <pre className="font-mono text-[13px] leading-[1.6] break-words whitespace-pre-wrap">
      {lines.map((line, index) => (
        <motion.span key={index} variants={APPEAR} className="block">
          {line}
        </motion.span>
      ))}
    </pre>
  );
}

function Tally({ model, done }: { model: ModelName; done: number }) {
  return (
    <ol className="mt-4 flex gap-1.5" aria-label="Results so far">
      {ROUNDS.map((question, index) => {
        const right = question[model].outcome === "correct";
        const known = index < done;
        return (
          <li key={question.id} className="relative h-6 flex-1 border-2 border-current">
            {known && right && (
              <motion.span
                className="absolute inset-0 origin-bottom bg-current"
                initial={{ scaleY: 0 }}
                animate={{ scaleY: 1 }}
                transition={{ duration: 0.3, ease: EASE }}
              />
            )}
            {known && !right && (
              <svg viewBox="0 0 10 10" className="absolute inset-0 m-auto size-3" aria-hidden>
                <path d="M1 1 9 9M9 1 1 9" stroke="currentColor" strokeWidth="2" />
              </svg>
            )}
            <span className="sr-only">{known ? (right ? "Right" : "Wrong") : "Not yet"}</span>
          </li>
        );
      })}
    </ol>
  );
}

function Verdict({ answer, shown }: { answer: Answer; shown: boolean }) {
  const right = answer.outcome === "correct";
  return (
    <p className="mt-4 h-13 text-xl font-extrabold">
      {shown && (
        <motion.span
          className="block"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25, ease: EASE }}
        >
          {right ? "Right" : answer.error ? "Wrong, rejected by the database" : "Wrong result"}
          {answer.error && (
            <span className="block truncate font-mono text-[13px] font-normal">{answer.error}</span>
          )}
        </motion.span>
      )}
    </p>
  );
}
