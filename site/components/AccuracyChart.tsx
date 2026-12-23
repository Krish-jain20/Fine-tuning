"use client";

import { motion } from "motion/react";
import results from "@/data/results.json";
import { EASE } from "@/lib/motion";
import { count, percent, points } from "@/lib/site";

const { accuracy, questions } = results.test;
const ROWS = [
  {
    name: "Untrained, simple prompt",
    color: "var(--color-base-model)",
    ...accuracy.untrained_simple,
  },
  {
    name: "Untrained, strong prompt with six examples",
    color: "var(--color-base-model)",
    ...accuracy.untrained_strong,
  },
  { name: "Fine-tuned, simple prompt", color: "var(--color-tuned-model)", ...accuracy.fine_tuned },
];
const TICKS = [0, 25, 50, 75, 100];

export function AccuracyChart() {
  return (
    <figure>
      <figcaption className="mb-4 font-semibold">
        Share of {count(questions)} test questions answered correctly
      </figcaption>
      <ul className="space-y-5">
        {ROWS.map((row) => {
          const [low, high] = row.interval_95;
          return (
            <li key={row.name}>
              <div className="mb-1 flex items-baseline justify-between gap-4">
                <span className="text-[15px]">{row.name}</span>
                <span className="text-xl font-bold">{percent(row.correct, questions)}</span>
              </div>
              <div
                className="relative h-5 bg-[linear-gradient(to_right,var(--color-line)_1px,transparent_1px)] bg-[length:25%_100%]"
                aria-hidden
              >
                <motion.div
                  data-reveal
                  initial={{ scaleX: 0 }}
                  whileInView={{ scaleX: 1 }}
                  viewport={{ once: true, amount: 1 }}
                  transition={{ duration: 0.9, ease: EASE }}
                  className="absolute inset-y-0 left-0 origin-left rounded-r-[4px]"
                  style={{ width: percent(row.correct, questions), background: row.color }}
                />
                <motion.div
                  data-reveal
                  initial={{ opacity: 0 }}
                  whileInView={{ opacity: 1 }}
                  viewport={{ once: true, amount: 1 }}
                  transition={{ duration: 0.3, delay: 0.7 }}
                  className="absolute top-1/2 h-2.5 -translate-y-1/2 border-x-2 border-ink"
                  style={{ left: `${low * 100}%`, width: `${(high - low) * 100}%` }}
                >
                  <div className="absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 bg-ink" />
                </motion.div>
              </div>
              <p className="mt-1 text-[13px] text-muted">
                {count(row.correct)} correct. 95% interval {points(low)}% to {points(high)}%.
              </p>
            </li>
          );
        })}
      </ul>
      <div className="relative mt-2 h-5 text-[13px] text-muted tabular-nums" aria-hidden>
        {TICKS.map((tick) => (
          <span
            key={tick}
            className={`absolute ${tick === 0 ? "" : tick === 100 ? "-translate-x-full" : "-translate-x-1/2"}`}
            style={{ left: `${tick}%` }}
          >
            {tick}%
          </span>
        ))}
      </div>
    </figure>
  );
}
