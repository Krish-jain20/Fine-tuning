export type Token = { text: string; kind: "keyword" | "text" | "other" };

const TOKEN = /'(?:[^']|'')*'|"(?:[^"]|"")*"|\s+|\w+|./gs;
const KEYWORDS = new Set(
  (
    "select from where join inner left outer cross on and or not in like between is null as " +
    "group order by having limit distinct intersect union except all asc desc " +
    "count sum avg min max case when then else end exists cast"
  ).split(" "),
);
const BREAK_BEFORE = new Set(
  "from where join inner left group order having limit intersect union except".split(" "),
);
const JOIN_WORDS = new Set(["inner", "left", "outer", "cross"]);

/** Split a query for display. Only the spacing changes: each main clause starts a new line. */
export function tokenize(sql: string): Token[] {
  const tokens: Token[] = [];
  let previous = "";
  let depth = 0;
  for (const [text] of sql.matchAll(TOKEN)) {
    if (/^\s+$/.test(text)) {
      tokens.push({ text: " ", kind: "other" });
      continue;
    }
    const word = text.toLowerCase();
    if (text === "(") depth += 1;
    if (text === ")") depth -= 1;
    const startsClause =
      (BREAK_BEFORE.has(word) && !(word === "join" && JOIN_WORDS.has(previous))) ||
      (word === "select" && ["intersect", "union", "except", "all"].includes(previous));
    if (startsClause && depth === 0 && tokens.at(-1)?.text === " ") {
      tokens[tokens.length - 1] = { text: "\n", kind: "other" };
    }
    tokens.push({
      text,
      kind: KEYWORDS.has(word) ? "keyword" : /^['"]/.test(text) ? "text" : "other",
    });
    previous = word;
  }
  return tokens;
}
