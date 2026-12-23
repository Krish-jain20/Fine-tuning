"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import outcomes from "@/data/outcomes.json";
import { MODELS, type ModelName } from "@/lib/types";
import CountUp from "./vendor/CountUp";

const COLUMNS = 47;
const ROWS = outcomes.length / COLUMNS; // 1,034 questions fill 22 rows exactly
const GAP = 0.18;
const WAVE_MS = 900;
const CELL_MS = 320;

const right = { base: 2, tuned: 3 } as const;
const total = (model: ModelName) =>
  outcomes.reduce((sum, row) => sum + (row[right[model]] as number), 0);
const share = (model: ModelName) => Number(((100 * total(model)) / outcomes.length).toFixed(1));
const groups = {
  both: outcomes.filter((row) => row[2] && row[3]).length,
  fixed: outcomes.filter((row) => !row[2] && row[3]).length,
  broken: outcomes.filter((row) => row[2] && !row[3]).length,
  neither: outcomes.filter((row) => !row[2] && !row[3]).length,
};

/** One square for every test question, filled when the chosen model got it right. */
export function Mosaic() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [model, setModel] = useState<ModelName>("base");
  const [hovered, setHovered] = useState<number | null>(null);
  const touched = useRef(false);
  // How full each square is now, so that a change halfway through a wave continues smoothly.
  const fill = useRef(outcomes.map((row) => row[2] as number));

  useEffect(() => {
    const timer = setTimeout(() => {
      if (!touched.current) setModel("tuned");
    }, 1100);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    const element = canvas.current!;
    const context = element.getContext("2d")!;
    const css = getComputedStyle(element);
    const color = (name: string) => css.getPropertyValue(`--color-${name}`).trim();
    const colors = {
      both: color("both"),
      fixed: color("tuned-model"),
      broken: color("base-model"),
      empty: color("line"),
    };
    const from = [...fill.current];
    const to = outcomes.map((row) => row[right[model]] as number);
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame = 0;

    function draw() {
      const cell = element.width / COLUMNS;
      const size = cell * (1 - GAP);
      context.clearRect(0, 0, element.width, element.height);
      outcomes.forEach((row, index) => {
        const x = (index % COLUMNS) * cell;
        const y = Math.floor(index / COLUMNS) * cell;
        context.fillStyle = colors.empty;
        context.fillRect(x, y, size, size);
        const amount = fill.current[index];
        if (amount <= 0) return;
        context.fillStyle = row[2] && row[3] ? colors.both : row[3] ? colors.fixed : colors.broken;
        const inset = (size * (1 - amount)) / 2;
        context.fillRect(x + inset, y + inset, size * amount, size * amount);
      });
    }

    function resize() {
      const width = element.clientWidth * devicePixelRatio;
      if (!width) return;
      element.width = width;
      element.height = (width / COLUMNS) * ROWS;
      draw();
    }

    const start = performance.now();
    function tick(now: number) {
      let moving = false;
      for (let index = 0; index < fill.current.length; index++) {
        const delay = ((index % COLUMNS) / COLUMNS) * WAVE_MS;
        const t = still ? 1 : Math.min(1, Math.max(0, (now - start - delay) / CELL_MS));
        fill.current[index] = from[index] + (to[index] - from[index]) * (1 - (1 - t) ** 3);
        if (t < 1) moving = true;
      }
      draw();
      if (moving) frame = requestAnimationFrame(tick);
    }

    const observer = new ResizeObserver(resize);
    observer.observe(element);
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, [model]);

  const label = useMemo(() => {
    if (hovered === null) return null;
    const row = outcomes[hovered];
    const verdict = (value: unknown) => (value ? "right" : "wrong");
    return {
      question: row[0] as string,
      detail: `Untrained: ${verdict(row[2])}. Fine-tuned: ${verdict(row[3])}.`,
    };
  }, [hovered]);

  return (
    <figure className="min-w-0">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <p className="text-[3.25rem] leading-none font-[850] tracking-[-0.03em]">
          <CountUp
            mode="roll"
            trigger="load"
            from={share("base")}
            to={share(model)}
            duration={1.2}
            suffix="%"
          />
          <span className="ml-2 text-base font-normal tracking-normal text-muted">right</span>
        </p>
        <div
          role="group"
          aria-label="Model"
          className="flex overflow-hidden rounded-card border border-ink"
        >
          {(Object.keys(MODELS) as ModelName[]).map((name) => (
            <button
              key={name}
              type="button"
              aria-pressed={model === name}
              onClick={() => {
                touched.current = true;
                setModel(name);
              }}
              className={`cursor-pointer px-3.5 py-2 text-[15px] font-semibold transition-colors duration-150 ${model === name ? "bg-ink text-on-ink" : "bg-surface hover:bg-wash"}`}
            >
              {MODELS[name].label}
            </button>
          ))}
        </div>
      </div>
      <canvas
        ref={canvas}
        role="img"
        aria-label={`${outcomes.length.toLocaleString("en-US")} squares, one for each test question. Both models got ${groups.both} right. Training fixed ${groups.fixed} and broke ${groups.broken}. Neither got ${groups.neither} right.`}
        className="block w-full"
        style={{ aspectRatio: `${COLUMNS} / ${ROWS}` }}
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          const column = Math.floor(((event.clientX - box.left) / box.width) * COLUMNS);
          const row = Math.floor(((event.clientY - box.top) / box.height) * ROWS);
          const index = row * COLUMNS + column;
          setHovered(column >= 0 && column < COLUMNS && outcomes[index] ? index : null);
        }}
        onPointerLeave={() => setHovered(null)}
      />
      <figcaption className="mt-3 min-h-[4.25rem] text-[13px] leading-snug text-muted">
        {label ? (
          <>
            <b className="block text-[15px] text-ink">{label.question}</b>
            {label.detail}
          </>
        ) : (
          <>
            <span className="mb-1.5 block text-[15px] text-ink">
              Every square is one real test question.
            </span>
            <span className="flex flex-wrap gap-x-4 gap-y-1">
              <Key color="var(--color-both)">Both right, {groups.both}</Key>
              <Key color="var(--color-tuned-model)">Fixed by training, {groups.fixed}</Key>
              <Key color="var(--color-base-model)">Broken by training, {groups.broken}</Key>
              <Key color="var(--color-line)">Both wrong, {groups.neither}</Key>
            </span>
          </>
        )}
      </figcaption>
    </figure>
  );
}

function Key({ color, children }: { color: string; children: React.ReactNode }) {
  return (
    <span className="flex items-center gap-1.5">
      <span aria-hidden className="size-2.5" style={{ background: color }} />
      {children}
    </span>
  );
}
