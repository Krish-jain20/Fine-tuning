"use client";

import { AnimatePresence, motion } from "motion/react";
import { count } from "@/lib/site";
import { EASE } from "@/lib/motion";
import { MODELS, type Answer, type ModelName, type Table } from "@/lib/types";
import { JoinLines } from "./JoinLines";

const NAMES = Object.keys(MODELS) as ModelName[];

/** The tables of the chosen database. `answers` is set once the SQL has appeared. */
export function Schema({
  tables,
  answers,
  layout = "rail",
}: {
  tables: Table[];
  /** "rail" stacks the tables in a side column. "map" spreads them out. */
  layout?: "rail" | "map";
  answers: Record<ModelName, Answer> | null;
}) {
  const usedBy = (table: string, column: string) =>
    NAMES.filter((name) => answers?.[name].uses?.[table]?.includes(column));

  const card = (table: Table) => {
    const lit = NAMES.some((name) => answers?.[name].uses?.[table.name]);
    const missing = new Map<string, ModelName[]>();
    for (const name of NAMES) {
      const wanted = answers?.[name].missing;
      if (wanted?.table === table.name) {
        missing.set(wanted.column, [...(missing.get(wanted.column) ?? []), name]);
      }
    }
    return (
      <section
        key={table.name}
        aria-label={`Table ${table.name}`}
        className={`relative overflow-hidden rounded-card border bg-surface transition-colors duration-200 ${lit ? "border-ink" : "border-line"}`}
      >
        <h3
          className={`flex items-baseline justify-between gap-2 border-b px-2 py-1 font-mono text-[13px] font-bold transition-colors duration-200 ${lit ? "border-ink bg-ink text-on-ink" : "border-line"}`}
        >
          <span className="break-all">{table.name}</span>
          <span className="shrink-0 font-sans text-xs font-normal opacity-80">
            {count(table.rows)} rows
          </span>
        </h3>
        <ul className="flex flex-wrap gap-x-1 gap-y-0.5 p-1 lg:block lg:p-0 lg:py-0.5">
          {table.columns.map((column) => {
            const models = usedBy(table.name, column.name);
            return (
              <li
                key={column.name}
                data-column={`${table.name}.${column.name}`}
                className="relative flex items-center gap-1.5 px-1.5 font-mono text-[12.5px] leading-[1.6] lg:px-2"
              >
                <AnimatePresence initial={false}>
                  {models.length > 0 && (
                    <motion.span
                      aria-hidden
                      className="absolute inset-0 origin-left bg-lit"
                      initial={{ scaleX: 0 }}
                      animate={{ scaleX: 1 }}
                      exit={{ opacity: 0 }}
                      transition={{ duration: 0.35, ease: EASE }}
                    />
                  )}
                </AnimatePresence>
                <span
                  className={`relative break-all transition-colors duration-200 ${models.length ? "text-on-lit" : ""}`}
                >
                  {column.name}
                </span>
                <span
                  className={`relative hidden text-[11px] lg:inline ${models.length ? "text-on-lit/75" : "text-muted"}`}
                >
                  {column.key ? "key" : column.link ? `→ ${column.link}` : ""}
                </span>
                <Marks models={models} />
              </li>
            );
          })}
          {[...missing].map(([column, models]) => (
            <motion.li
              key={`missing-${column}`}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.35, delay: 0.25, ease: EASE }}
              className="flex items-center gap-1.5 border border-dashed border-wrong bg-wrong-wash px-1.5 font-mono text-[12.5px] leading-[1.6] text-wrong lg:mx-1 lg:my-0.5 lg:px-1"
            >
              <s className="break-all">{column}</s>
              <span className="font-sans text-xs">doesn’t exist here</span>
              <Marks models={models} />
            </motion.li>
          ))}
        </ul>
      </section>
    );
  };

  return (
    <div>
      <ul className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted">
        <li>Used by:</li>
        {NAMES.map((name) => (
          <li key={name} className="flex items-center gap-1.5">
            <Mark model={name} /> {MODELS[name].label}
          </li>
        ))}
      </ul>
      <div
        className={
          layout === "map"
            ? "relative grid items-start gap-x-20 gap-y-5 lg:grid-cols-2 lg:pl-3"
            : "relative space-y-2.5 lg:pl-5"
        }
      >
        <JoinLines answers={answers} />
        {layout === "map"
          ? twoColumns(tables).map((column, index) => (
              <div key={index} className="space-y-5">
                {column.map(card)}
              </div>
            ))
          : tables.map(card)}
      </div>
    </div>
  );
}

/** Puts each table under the shorter column, so that the map has no big holes. */
function twoColumns(tables: Table[]): Table[][] {
  const columns: { height: number; tables: Table[] }[] = [
    { height: 0, tables: [] },
    { height: 0, tables: [] },
  ];
  for (const table of tables) {
    const shorter = columns[0].height <= columns[1].height ? columns[0] : columns[1];
    shorter.tables.push(table);
    shorter.height += table.columns.length + 3;
  }
  return columns.map((column) => column.tables);
}

function Marks({ models }: { models: ModelName[] }) {
  if (models.length === 0) return null;
  return (
    <span className="relative ml-auto flex gap-0.5">
      {models.map((name) => (
        <Mark key={name} model={name} />
      ))}
      <span className="sr-only">
        used by {models.map((name) => MODELS[name].label).join(" and ")}
      </span>
    </span>
  );
}

export function Mark({ model }: { model: ModelName }) {
  // The shapes differ too, so the two models never depend on color alone.
  return (
    <span
      aria-hidden
      className={`inline-block size-2.5 shrink-0 ${model === "base" ? "rounded-full" : ""}`}
      style={{ background: MODELS[model].color }}
    />
  );
}
