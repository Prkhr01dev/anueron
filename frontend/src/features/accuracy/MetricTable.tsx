import type { Schemas } from "../../api/client.ts";
import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";

const text = strings.accuracy;

export type Metric = Schemas["MetricResult"];

interface MetricTableProps {
  label: string;
  metrics: readonly Metric[];
  /** What a result says that nobody has. */
  without?: string;
  /** For a table that repeats metrics explained above it. */
  isShort?: boolean;
}

// The roles repeat what the elements mean: browsers drop it once a phone lays rows out as a grid.
export function MetricTable({
  label,
  metrics,
  without = text.notMeasured,
  isShort = false,
}: MetricTableProps) {
  return (
    <table
      className="block w-full border-collapse text-left sm:table"
      role="table"
      aria-label={label}
    >
      <thead className="max-sm:sr-only" role="rowgroup">
        <tr className="border-b text-sm text-muted-foreground" role="row">
          <th className="px-5 py-2.5 font-medium" role="columnheader">
            {text.results.metric}
          </th>
          <th className="w-56 px-3 py-2.5 font-medium" role="columnheader">
            {text.results.result}
          </th>
          <th className="w-32 py-2.5 pr-5 pl-3 font-medium" role="columnheader">
            {text.results.target}
          </th>
        </tr>
      </thead>
      <tbody className="block sm:table-row-group" role="rowgroup">
        {metrics.map((each) => (
          <tr
            key={each.metric}
            className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-2 border-b px-4 py-3.5 last:border-b-0 sm:table-row"
            role="row"
          >
            <th
              className="col-span-full font-normal sm:px-5 sm:py-3 sm:align-top"
              scope="row"
              role="rowheader"
            >
              <span className="font-semibold">{each.title}</span>
              {!isShort && (
                <span className="block max-w-[38rem] text-sm text-muted-foreground">
                  {each.meaning}
                </span>
              )}
            </th>
            <td className="sm:px-3 sm:py-3 sm:align-top" role="cell">
              <Measured metric={each} without={without} />
            </td>
            <td
              className="text-right whitespace-nowrap sm:py-3 sm:pr-5 sm:pl-3 sm:text-left sm:align-top"
              role="cell"
            >
              <span className="text-sm text-muted-foreground sm:hidden" aria-hidden="true">
                {text.results.target}{" "}
              </span>
              {each.target}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Measured({ metric, without }: { metric: Metric; without: string }) {
  const { measured, is_met, reason } = metric;
  if (measured === null) {
    return (
      <>
        <Tag text={without} />
        {reason && (
          <span className="block text-sm text-muted-foreground">{text.results.reason(reason)}</span>
        )}
      </>
    );
  }
  return (
    <>
      <span className="block font-semibold">{measured}</span>
      <Tag
        tone={is_met ? "good" : "danger"}
        text={is_met ? text.results.met : text.results.missed}
      />
    </>
  );
}
