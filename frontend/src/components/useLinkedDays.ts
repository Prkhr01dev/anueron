import { changeSearchParams, useSearchParam } from "../app/router.tsx";
import { dayFrom } from "../json.ts";
import { strings } from "../strings/index.ts";
import { formatDays } from "./period.ts";
import type { Filter } from "./Toolbar.tsx";

/** The days a link from the dashboard asked a list for, and the pill that takes them away. */
export function useLinkedDays(change: (none: { from: ""; to: "" }) => void = changeSearchParams): {
  days: { from: string | null; to: string | null };
  filters: Filter[];
} {
  const [fromParam] = useSearchParam("from");
  const [toParam] = useSearchParam("to");
  const from = dayFrom(fromParam);
  const to = dayFrom(toParam);
  if (!from || !to) return { days: { from: null, to: null }, filters: [] };
  const shown = formatDays({ first: from, last: to });
  const filter: Filter = {
    key: "days",
    type: "fixed",
    label: strings.dashboard.period,
    value: shown,
    shown,
    onChange: () => change({ from: "", to: "" }),
  };
  return { days: { from, to }, filters: [filter] };
}
