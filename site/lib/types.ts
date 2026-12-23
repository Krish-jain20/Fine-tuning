export type ModelName = "base" | "tuned";
export type Uses = Record<string, string[]>;
export type Cell = string | number | null;

export interface Column {
  name: string;
  type: string;
  key: boolean;
  link: string | null;
}

export interface Table {
  name: string;
  rows: number;
  columns: Column[];
}

export interface Result {
  columns: string[];
  rows: Cell[][];
  total: number;
}

export interface Answer {
  sql: string | null;
  outcome: "correct" | "wrong_result" | "sql_error" | "timed_out" | "no_sql";
  error?: string;
  missing?: { table: string | null; column: string } | null;
  uses?: Uses;
  /** [table, column, table, column] for each pair of columns the query sets equal. */
  joins?: [string, string, string, string][];
  result?: Result;
}

export interface Run {
  id: string;
  question: string;
  base: Answer;
  tuned: Answer;
  reference: { sql: string; result: Result };
}

export interface Runs {
  id: string;
  tables: Table[];
  questions: Run[];
}

export const MODELS: Record<ModelName, { label: string; color: string }> = {
  base: { label: "Untrained", color: "var(--color-base-model)" },
  tuned: { label: "Fine-tuned", color: "var(--color-tuned-model)" },
};
