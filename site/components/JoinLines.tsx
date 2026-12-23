"use client";

import { AnimatePresence, motion } from "motion/react";
import { useLayoutEffect, useRef, useState } from "react";
import { EASE } from "@/lib/motion";
import { MODELS, type Answer, type ModelName } from "@/lib/types";

const NAMES = Object.keys(MODELS) as ModelName[];
const RADIUS = 5;

interface Line {
  key: string;
  color: string;
  path: string;
}

/**
 * Draws a line between two columns when a query joins on them. Only for wide screens. The parent
 * element must be positioned and hold the columns.
 */
export function JoinLines({ answers }: { answers: Record<ModelName, Answer> | null }) {
  const svg = useRef<SVGSVGElement>(null);
  const [lines, setLines] = useState<Line[]>([]);

  useLayoutEffect(() => {
    const container = svg.current!.parentElement!;

    function measure() {
      const origin = container.getBoundingClientRect();
      const find = (table: string, column: string) =>
        container
          .querySelector(`[data-column="${CSS.escape(`${table}.${column}`)}"]`)
          ?.getBoundingClientRect();
      const next: Line[] = [];
      NAMES.forEach((name, model) => {
        answers?.[name].joins?.forEach(([fromTable, fromColumn, toTable, toColumn], index) => {
          const a = find(fromTable, fromColumn);
          const b = find(toTable, toColumn);
          if (!a || !b) return;
          next.push({
            key: `${name}-${index}-${fromTable}-${toTable}`,
            color: MODELS[name].color,
            path: route(a, b, origin, model, index),
          });
        });
      });
      setLines(next);
    }

    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(container);
    return () => observer.disconnect();
  }, [answers]);

  return (
    <svg
      ref={svg}
      aria-hidden
      className="pointer-events-none absolute inset-0 z-10 hidden size-full overflow-visible lg:block"
    >
      <AnimatePresence>
        {lines.map((line) => (
          <motion.path
            key={line.key}
            d={line.path}
            fill="none"
            stroke={line.color}
            strokeWidth={2}
            strokeLinecap="round"
            initial={{ pathLength: 0, opacity: 0 }}
            animate={{ pathLength: 1, opacity: 1 }}
            exit={{ opacity: 0, transition: { duration: 0.12 } }}
            transition={{ duration: 0.6, delay: 0.25, ease: EASE }}
          />
        ))}
      </AnimatePresence>
    </svg>
  );
}

/** Tables above each other are joined around the left edge, others straight across the gap. */
function route(a: DOMRect, b: DOMRect, origin: DOMRect, model: number, index: number): string {
  const nudge = model === 0 ? -3 : 3;
  const ay = a.top + a.height / 2 - origin.top + nudge;
  const by = b.top + b.height / 2 - origin.top + nudge;
  if (a.left < b.right && b.left < a.right) {
    const x = Math.min(a.left, b.left) - origin.left;
    const out = x - 5 - model * 4 - index * 5;
    const [top, bottom] = ay < by ? [ay, by] : [by, ay];
    return (
      `M${x} ${top}H${out + RADIUS}Q${out} ${top} ${out} ${top + RADIUS}` +
      `V${bottom - RADIUS}Q${out} ${bottom} ${out + RADIUS} ${bottom}H${x}`
    );
  }
  const [left, right, ly, ry] = a.left < b.left ? [a, b, ay, by] : [b, a, by, ay];
  const x1 = left.right - origin.left;
  const x2 = right.left - origin.left;
  const middle = (x1 + x2) / 2;
  return `M${x1} ${ly}C${middle} ${ly} ${middle} ${ry} ${x2} ${ry}`;
}
