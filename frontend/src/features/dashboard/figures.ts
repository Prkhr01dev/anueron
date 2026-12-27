import type { Schemas } from "../../api/client.ts";
import type { Days } from "../../components/period.ts";

/** What is worked out from the figures before they are shown. Nothing here is a new number. */

type Path = Schemas["CallPath"];

export const PATH_STEPS = [
  "calls",
  "completed",
  "with_request",
  "with_approved_request",
  "with_order",
] as const satisfies readonly (keyof Path)[];
export type StepName = (typeof PATH_STEPS)[number];

export interface PathStep {
  name: StepName;
  calls: number;
  /** Calls that did not get here from the step before. */
  gone: number;
  /** Those of them that neither wait nor asked for something else. */
  lost: number;
  /** More were lost here than at any other step. */
  isWorst: boolean;
}

export function pathOf(path: Path): PathStep[] {
  const steps = PATH_STEPS.map((name, index) => {
    const before = PATH_STEPS[index - 1];
    const gone = before ? path[before] - path[name] : 0;
    // An approved request without an order asked for something else, so nothing was lost.
    const lost =
      name === "with_order" ? 0 : name === "with_approved_request" ? gone - path.waiting : gone;
    return { name, calls: path[name], gone, lost };
  });
  const most = Math.max(...steps.map(({ lost }) => lost));
  const worst = steps.filter(({ lost }) => lost === most);
  return steps.map((step) => ({
    ...step,
    isWorst: most > 0 && worst.length === 1 && step === worst[0],
  }));
}

type DayCalls = Schemas["DayCalls"];
export type Outcome = Exclude<keyof DayCalls, "date">;
export const OUTCOMES = [
  "completed",
  "ended_early",
  "not_reached",
  "processing",
] as const satisfies readonly Outcome[];

export interface Bar {
  span: Days;
  values: Record<Outcome, number>;
  /** All calls, as many days earlier. */
  before: number;
}

/** More bars than this could no longer be told apart, so each one stands for a week. */
const MOST_BARS = 45;

/** A bar for each day or week, with the calls before it. They add up to the same totals. */
export function barsOf(days: readonly DayCalls[], before: readonly number[]): Bar[] {
  const size = days.length > MOST_BARS ? 7 : 1;
  const starts = days.filter((_, index) => index % size === 0);
  return starts.map(({ date }, index) => {
    const from = index * size;
    const own = days.slice(from, from + size);
    const count = (outcome: Outcome) => own.reduce((sum, day) => sum + day[outcome], 0);
    return {
      span: { first: date, last: own.at(-1)?.date ?? date },
      values: {
        completed: count("completed"),
        ended_early: count("ended_early"),
        not_reached: count("not_reached"),
        processing: count("processing"),
      },
      before: before.slice(from, from + size).reduce((sum, calls) => sum + calls, 0),
    };
  });
}

/** 67 for 8 of 12. Null for nothing out of nothing, which is no share. */
export function percentOf(part: number, whole: number): number | null {
  return whole === 0 ? null : Math.round((part / whole) * 100);
}

type Hour = Schemas["HourCalls"];

export interface HourGrid {
  /** Every hour from the first with a call to the last, on any day. */
  hours: number[];
  /** For each weekday from Monday: its calls in each of those hours. */
  rows: { weekday: number; calls: number[] }[];
  most: number;
}

export function hourGridOf(cells: readonly Hour[]): HourGrid {
  const used = cells.map(({ hour }) => hour);
  const first = Math.min(...used);
  const hours = Array.from({ length: Math.max(...used) - first + 1 }, (_, index) => first + index);
  const callsAt = new Map(cells.map(({ weekday, hour, calls }) => [`${weekday} ${hour}`, calls]));
  return {
    hours,
    rows: [1, 2, 3, 4, 5, 6, 7].map((weekday) => ({
      weekday,
      calls: hours.map((hour) => callsAt.get(`${weekday} ${hour}`) ?? 0),
    })),
    most: Math.max(...cells.map(({ calls }) => calls)),
  };
}

/** The hours of the day with the most calls, over all weekdays. More than one when equal. */
export function busiestHours(cells: readonly Hour[]): { hours: number[]; calls: number } {
  const byHour = new Map<number, number>();
  for (const { hour, calls } of cells) byHour.set(hour, (byHour.get(hour) ?? 0) + calls);
  const most = Math.max(0, ...byHour.values());
  const hours = [...byHour].filter(([, calls]) => calls === most).map(([hour]) => hour);
  return { hours: hours.toSorted((one, other) => one - other), calls: most };
}

/** From 1 to 5, for the shade. A cell without a call has none. */
export function shadeOf(calls: number, most: number): number {
  return calls === 0 ? 0 : Math.ceil((calls / most) * 5);
}

/** Where an arrow key goes from one cell with calls: only to other cells with calls. */
export function cellAfter(
  cells: readonly Pick<Hour, "weekday" | "hour">[],
  from: Pick<Hour, "weekday" | "hour">,
  key: string,
): Pick<Hour, "weekday" | "hour"> | undefined {
  const inRow = cells.filter(({ weekday }) => weekday === from.weekday);
  const above = cells.filter(({ weekday }) => weekday < from.weekday);
  const below = cells.filter(({ weekday }) => weekday > from.weekday);
  switch (key) {
    case "ArrowLeft":
      return inRow.findLast(({ hour }) => hour < from.hour);
    case "ArrowRight":
      return inRow.find(({ hour }) => hour > from.hour);
    case "ArrowUp":
      return closest(above, above.at(-1)?.weekday, from.hour);
    case "ArrowDown":
      return closest(below, below[0]?.weekday, from.hour);
    default:
      return undefined;
  }
}

function closest(
  cells: readonly Pick<Hour, "weekday" | "hour">[],
  row: number | undefined,
  hour: number,
) {
  return cells
    .filter(({ weekday }) => weekday === row)
    .toSorted((one, other) => Math.abs(one.hour - hour) - Math.abs(other.hour - hour))[0];
}

export interface Phrase {
  text: string;
  href: string;
}

/**
 * A sentence of the server with links on its figures. A phrase that is not in it, because the
 * server words it differently, is left out: the sentence itself is never changed.
 */
export function linked(sentence: string, phrases: readonly Phrase[]): (string | Phrase)[] {
  const parts: (string | Phrase)[] = [];
  let rest = sentence;
  for (const phrase of phrases) {
    const at = rest.search(new RegExp(`(?<!\\d)${phrase.text}\\b`));
    if (at < 0) continue;
    if (at > 0) parts.push(rest.slice(0, at));
    parts.push(phrase);
    rest = rest.slice(at + phrase.text.length);
  }
  if (rest) parts.push(rest);
  return parts;
}

type Attention = Schemas["Attention"];

/** The items of the first section that are not zero, in the order of their urgency. */
export function needsOf(attention: Attention) {
  const { requests, running_out } = attention;
  const all = [
    { name: "requests", count: requests.count },
    { name: "late_orders", count: attention.late_orders },
    { name: "orders_due_today", count: attention.orders_due_today },
    { name: "value_calls", count: attention.value_calls },
    { name: "unread_calls", count: attention.unread_calls },
    { name: "message_problems", count: attention.message_problems },
    { name: "empty_products", count: attention.empty_products },
    { name: "running_out", count: running_out.length },
    { name: "unknown_calls", count: attention.unknown_calls },
  ] as const;
  return all.filter(({ count }) => count > 0);
}
export type NeedName = ReturnType<typeof needsOf>[number]["name"];
