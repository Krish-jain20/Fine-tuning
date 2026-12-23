"use client";

import { motion } from "motion/react";
import { useRef, useState } from "react";
import results from "@/data/results.json";
import { EASE } from "@/lib/motion";
import { Sql } from "./Sql";

const { groups } = results.failures;
const total = groups.reduce((sum, group) => sum + group.count, 0);

export function Failures() {
  const [active, setActive] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);

  function onKeyDown(event: React.KeyboardEvent) {
    const change = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key];
    if (!change) return;
    event.preventDefault();
    const next = (active + change + groups.length) % groups.length;
    setActive(next);
    tabs.current[next]?.focus();
  }

  return (
    <div className="grid gap-x-10 gap-y-6 lg:grid-cols-[19rem_minmax(0,1fr)]">
      <div
        role="tablist"
        aria-label="Causes of failure"
        aria-orientation="vertical"
        onKeyDown={onKeyDown}
      >
        {groups.map((group, index) => (
          <button
            key={group.cause}
            ref={(element) => {
              tabs.current[index] = element;
            }}
            type="button"
            role="tab"
            id={`tab-${group.cause}`}
            aria-selected={index === active}
            aria-controls={`panel-${group.cause}`}
            tabIndex={index === active ? 0 : -1}
            onClick={() => setActive(index)}
            className={`relative flex w-full cursor-pointer items-baseline justify-between gap-3 border-b border-line px-3 py-2.5 text-left transition-colors duration-150 first:border-t ${index === active ? "text-on-ink" : "hover:bg-surface"}`}
          >
            {index === active && (
              <motion.span
                layoutId="chosen-cause"
                className="absolute inset-0 bg-ink"
                transition={{ duration: 0.35, ease: EASE }}
              />
            )}
            <span className="relative font-semibold">{group.title}</span>
            <span className="relative shrink-0 text-[13px] tabular-nums">
              {group.count} of {total}
            </span>
          </button>
        ))}
      </div>
      {groups.map((group, index) => (
        <div
          key={group.cause}
          role="tabpanel"
          id={`panel-${group.cause}`}
          aria-labelledby={`tab-${group.cause}`}
          hidden={index !== active}
          className="min-w-0"
        >
          {group.examples.map((example, position) => (
            <details
              key={example.id}
              open={position === 0}
              className="border-b border-line first:border-t"
            >
              <summary className="cursor-pointer py-2.5 font-semibold hover:bg-surface">
                {example.question}
              </summary>
              <div className="pb-5">
                <p className="mb-4 max-w-[68ch]">{example.explanation}</p>
                <div className="grid gap-5 md:grid-cols-2">
                  <div className="min-w-0">
                    <h3 className="mb-1 text-[13px] font-semibold">The model wrote</h3>
                    <Sql sql={example.predicted_sql} />
                    {example.error && (
                      <p className="mt-2 border-l-4 border-wrong bg-wrong-wash px-3 py-1.5 font-mono text-[13px] break-words">
                        {example.error}
                      </p>
                    )}
                  </div>
                  <div className="min-w-0">
                    <h3 className="mb-1 text-[13px] font-semibold">The reference</h3>
                    <Sql sql={example.correct_sql} />
                  </div>
                </div>
                <p className="mt-3 text-[13px] text-muted">
                  Database {example.database}, question {example.id}
                </p>
              </div>
            </details>
          ))}
        </div>
      ))}
    </div>
  );
}
