"use client";

import { motion } from "motion/react";
import { APPEAR } from "@/lib/motion";
import { tokenize, type Token } from "@/lib/sql";

/**
 * A query, with the column that doesn't exist underlined if there is one. Inside a motion parent
 * with "off" and "on" states, its lines appear one after another.
 */
export function Sql({ sql, missing }: { sql: string; missing?: string }) {
  const lines: Token[][] = [[]];
  for (const token of tokenize(sql)) {
    if (token.text === "\n") lines.push([]);
    else lines[lines.length - 1].push(token);
  }
  return (
    <pre className="font-mono text-[13px] leading-[1.65] break-words whitespace-pre-wrap">
      <code>
        {lines.map((line, index) => (
          <motion.span key={index} variants={APPEAR} className="block">
            {line.map((token, position) => (
              <Word key={position} token={token} missing={missing} />
            ))}
          </motion.span>
        ))}
      </code>
    </pre>
  );
}

function Word({ token, missing }: { token: Token; missing?: string }) {
  if (missing && token.text.toLowerCase() === missing.toLowerCase()) {
    return (
      <span className="text-wrong underline decoration-wavy decoration-1 underline-offset-4">
        {token.text}
      </span>
    );
  }
  if (token.kind === "keyword") return <b>{token.text}</b>;
  if (token.kind === "text") return <span className="text-muted">{token.text}</span>;
  return token.text;
}
