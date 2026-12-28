import { formatDayRange, formatShortDay, todayInIndia } from "../format.ts";
import { dayAfter, dayFrom } from "../json.ts";
import { strings } from "../strings/index.ts";

/** Whole days in India as YYYY-MM-DD, both included. */
export interface Days {
  first: string;
  last: string;
}

/** The server refuses a longer period. */
export const MAX_DAYS = 92;

export const PRESETS = ["today", "7d", "30d", "month"] as const;
export type Preset = (typeof PRESETS)[number];
export const DEFAULT_PRESET: Preset = "7d";

export function daysOf(preset: Preset, today = todayInIndia()): Days {
  const first = {
    today,
    "7d": dayAfter(today, -6),
    "30d": dayAfter(today, -29),
    month: `${today.slice(0, 7)}-01`,
  }[preset];
  return { first, last: today };
}

export function lengthOf({ first, last }: Days): number {
  return (Date.parse(last) - Date.parse(first)) / 86_400_000 + 1;
}

/** The two ends, in whichever order they were picked. */
export function between(one: string, other: string): Days {
  return one <= other ? { first: one, last: other } : { first: other, last: one };
}

export interface Period {
  /** Null when the days were chosen one by one. */
  preset: Preset | null;
  days: Days;
}

interface PeriodAddress {
  period: string;
  from: string;
  to: string;
}

/** What an address asks for. Anybody can edit one, so whatever cannot be shown is the default. */
export function periodFrom(address: PeriodAddress, today = todayInIndia()): Period {
  const from = dayFrom(address.from);
  const to = dayFrom(address.to);
  if (from && to) {
    const days = between(from, to);
    if (days.last <= today && lengthOf(days) <= MAX_DAYS) return { preset: null, days };
  }
  const preset = PRESETS.find((name) => name === address.period) ?? DEFAULT_PRESET;
  return { preset, days: daysOf(preset, today) };
}

/** The other way round. The default needs nothing in the address. */
export function addressOf(chosen: Preset | Days): PeriodAddress {
  if (typeof chosen === "string") {
    return { period: chosen === DEFAULT_PRESET ? "" : chosen, from: "", to: "" };
  }
  return { period: "", from: chosen.first, to: chosen.last };
}

export function formatDays({ first, last }: Days): string {
  return formatDayRange(first, last);
}

/** The heading over what happened on a day: "Today", "Yesterday" or "24 Dec". */
export function dayName(day: string, today = todayInIndia()): string {
  if (day === today) return strings.common.today;
  return day === dayAfter(today, -1) ? strings.common.yesterday : formatShortDay(day);
}

export interface DayOf<Row> {
  day: string;
  rows: Row[];
}

/** Neighbours from the same day in India, in the order that they came in. */
export function groupByDay<Row>(rows: readonly Row[], timeOf: (row: Row) => string): DayOf<Row>[] {
  const days: DayOf<Row>[] = [];
  for (const row of rows) {
    const day = todayInIndia(new Date(timeOf(row)));
    const last = days.at(-1);
    if (last?.day === day) last.rows.push(row);
    else days.push({ day, rows: [row] });
  }
  return days;
}
