import { count } from "@/lib/site";
import type { Result } from "@/lib/types";

export function ResultTable({ result, label }: { result: Result; label: string }) {
  if (result.total === 0) {
    return <p className="text-sm text-muted">The query ran and returned no rows.</p>;
  }
  const hidden = result.total - result.rows.length;
  return (
    <div>
      <div
        className="overflow-x-auto border border-line bg-surface"
        tabIndex={0}
        role="region"
        aria-label={label}
      >
        <table className="w-full border-collapse font-mono text-[13px] tabular-nums">
          <thead>
            <tr>
              {result.columns.map((column, index) => (
                <th
                  key={index}
                  scope="col"
                  className="border-r border-b border-line bg-page px-2 py-1 text-left font-bold last:border-r-0"
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.map((row, index) => (
              <tr key={index}>
                {row.map((cell, position) => (
                  <td
                    key={position}
                    className="border-r border-b border-line px-2 py-1 last:border-r-0"
                  >
                    {cell === null ? <i className="text-muted">null</i> : String(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-1 text-[13px] text-muted">
        {count(result.total)} {result.total === 1 ? "row" : "rows"}
        {hidden > 0 && `, first ${result.rows.length} shown`}
      </p>
    </div>
  );
}
