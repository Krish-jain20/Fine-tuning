import { tokenize } from "@/lib/sql";

/** A query, with the column that doesn't exist underlined if there is one. */
export function Sql({ sql, missing }: { sql: string; missing?: string }) {
  return (
    <pre className="font-mono text-[13px] leading-[1.65] break-words whitespace-pre-wrap">
      <code>
        {tokenize(sql).map((token, index) => {
          if (missing && token.text.toLowerCase() === missing.toLowerCase()) {
            return (
              <span
                key={index}
                className="text-wrong underline decoration-wavy decoration-1 underline-offset-4"
              >
                {token.text}
              </span>
            );
          }
          if (token.kind === "keyword") return <b key={index}>{token.text}</b>;
          if (token.kind === "text") {
            return (
              <span key={index} className="text-muted">
                {token.text}
              </span>
            );
          }
          return token.text;
        })}
      </code>
    </pre>
  );
}
