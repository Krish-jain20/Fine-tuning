"use client";

import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import results from "@/data/results.json";
import { EASE } from "@/lib/motion";

const { training_loss: training, validation_loss: validation, steps } = results.training;
const HEIGHT = 260;
const MARGIN = { top: 12, right: 92, bottom: 36, left: 36 };
const TOP = 0.35;
const Y_TICKS = [0, 0.1, 0.2, 0.3];
const DRAW = {
  "data-reveal": true,
  initial: { pathLength: 0 },
  whileInView: { pathLength: 1 },
  viewport: { once: true, amount: 0.6 },
  transition: { duration: 1.4, ease: EASE },
};
const X_TICKS = [0, 200, 400, 600, 800];

export function LossChart() {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(560);
  const [index, setIndex] = useState<number | null>(null);

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(box.current!);
    return () => observer.disconnect();
  }, []);

  const x = (step: number) => MARGIN.left + (step / steps) * (width - MARGIN.left - MARGIN.right);
  const y = (loss: number) => MARGIN.top + (1 - loss / TOP) * (HEIGHT - MARGIN.top - MARGIN.bottom);
  const line = (points: { step: number; loss: number }[]) =>
    points
      .map((p, i) => `${i ? "L" : "M"}${x(p.step).toFixed(1)} ${y(p.loss).toFixed(1)}`)
      .join("");

  const point = index === null ? null : training[index];
  // Validation loss was measured every 100 steps, so show the latest one, with its step.
  const checked = point && validation.findLast((entry) => entry.step <= point.step);

  function move(clientX: number, target: Element) {
    const step =
      ((clientX - target.getBoundingClientRect().left - MARGIN.left) /
        (width - MARGIN.left - MARGIN.right)) *
      steps;
    const nearest = Math.round(step / 10) - 1;
    setIndex(Math.max(0, Math.min(training.length - 1, nearest)));
  }

  return (
    <figure>
      <figcaption className="mb-1 font-semibold">Loss during training</figcaption>
      <p className="mb-3 text-[13px] text-muted">
        Lower means the model’s wording is closer to the reference SQL.
      </p>
      <div ref={box} className="relative">
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          tabIndex={0}
          aria-label="Line chart. Training loss falls from 0.32 to 0.05. Validation loss is lowest at step 200, at 0.16, and ends at 0.18. Use the arrow keys to read values."
          className="block max-w-full touch-pan-y text-[12px]"
          onPointerMove={(event) => move(event.clientX, event.currentTarget)}
          onPointerLeave={() => setIndex(null)}
          onBlur={() => setIndex(null)}
          onKeyDown={(event) => {
            const change = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
            if (!change) return;
            event.preventDefault();
            setIndex(Math.max(0, Math.min(training.length - 1, (index ?? -1) + change)));
          }}
        >
          {Y_TICKS.map((tick) => (
            <g key={tick}>
              <line
                x1={MARGIN.left}
                x2={width - MARGIN.right}
                y1={y(tick)}
                y2={y(tick)}
                stroke={tick ? "var(--color-line)" : "var(--color-line-strong)"}
              />
              <text x={MARGIN.left - 8} y={y(tick) + 4} textAnchor="end" fill="var(--color-muted)">
                {tick.toFixed(1)}
              </text>
            </g>
          ))}
          {X_TICKS.map((tick) => (
            <text
              key={tick}
              x={x(tick)}
              y={HEIGHT - 18}
              textAnchor="middle"
              fill="var(--color-muted)"
            >
              {tick}
            </text>
          ))}
          <text x={x(steps / 2)} y={HEIGHT - 2} textAnchor="middle" fill="var(--color-muted)">
            Training step
          </text>
          <motion.path
            {...DRAW}
            d={line(training)}
            fill="none"
            stroke="var(--color-line-strong)"
            strokeWidth={2}
            strokeLinejoin="round"
          />
          <motion.path
            {...DRAW}
            d={line(validation)}
            fill="none"
            stroke="var(--color-ink)"
            strokeWidth={2}
            strokeLinejoin="round"
          />
          {validation.map((p) => (
            <circle
              key={p.step}
              cx={x(p.step)}
              cy={y(p.loss)}
              r={4}
              fill="var(--color-ink)"
              stroke="var(--color-page)"
              strokeWidth={2}
            />
          ))}
          <text
            x={x(steps) + 10}
            y={y(validation.at(-1)!.loss) + 4}
            fill="var(--color-ink)"
            fontWeight={650}
          >
            Validation
          </text>
          <text
            x={x(steps) + 10}
            y={y(training.at(-1)!.loss) + 4}
            fill="var(--color-muted)"
            fontWeight={650}
          >
            Training
          </text>
          {point && (
            <g pointerEvents="none">
              <line
                x1={x(point.step)}
                x2={x(point.step)}
                y1={MARGIN.top}
                y2={y(0)}
                stroke="var(--color-ink)"
              />
              <circle
                cx={x(point.step)}
                cy={y(point.loss)}
                r={4}
                fill="var(--color-line-strong)"
                stroke="var(--color-page)"
                strokeWidth={2}
              />
            </g>
          )}
        </svg>
        {point && (
          <div
            role="status"
            className="pointer-events-none absolute top-0 border border-ink bg-surface px-2 py-1 text-[13px] whitespace-nowrap"
            style={
              x(point.step) > width / 2
                ? { right: width - x(point.step) + 10 }
                : { left: x(point.step) + 10 }
            }
          >
            <b>Step {point.step}</b>
            <br />
            Training {point.loss.toFixed(3)}
            {checked && (
              <>
                <br />
                Validation {checked.loss.toFixed(3)}
                {checked.step !== point.step && ` (step ${checked.step})`}
              </>
            )}
          </div>
        )}
      </div>
      <details className="mt-3 text-[15px]">
        <summary className="link cursor-pointer">Validation loss as a table</summary>
        <table className="mt-2 border-collapse text-[13px] tabular-nums">
          <thead>
            <tr>
              <th scope="col" className="border border-line px-2 py-1 text-left">
                Step
              </th>
              <th scope="col" className="border border-line px-2 py-1 text-left">
                Loss
              </th>
            </tr>
          </thead>
          <tbody>
            {validation.map((p) => (
              <tr key={p.step}>
                <td className="border border-line px-2 py-1">{p.step}</td>
                <td className="border border-line px-2 py-1">{p.loss.toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
