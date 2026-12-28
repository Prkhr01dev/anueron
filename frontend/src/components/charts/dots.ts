import { todayInIndia } from "../../format.ts";

/** Where each call stands in the picture of a few days, apart from its drawing. */

const HOUR_MS = 3_600_000;
/** India is as far from UTC all year. */
const INDIA_MS = 5.5 * HOUR_MS;
const MOST_DAYS = 7;
const LEAST_HOURS = 12;
/** Beside each other, or over each other while each can still be told apart. */
const APART = 15;
const CLOSEST = 8;
/** What "+12" needs at the end of a row. */
const MORE_WIDTH = 30;

/** 13.5 at half past one in India. */
export function hourAt(iso: string): number {
  return ((Date.parse(iso) + INDIA_MS) % (24 * HOUR_MS)) / HOUR_MS;
}

export interface DayRow<Call> {
  day: string;
  calls: Call[];
}

/** A row for each of the newest days with a call, the oldest first, as its calls are. */
export function dayRowsOf<Call extends { at: string }>(calls: readonly Call[]): DayRow<Call>[] {
  const rows = new Map<string, Call[]>();
  for (const call of calls.toSorted((one, other) => Date.parse(one.at) - Date.parse(other.at))) {
    const day = todayInIndia(new Date(call.at));
    rows.set(day, [...(rows.get(day) ?? []), call]);
  }
  return [...rows].slice(-MOST_DAYS).map(([day, calls]) => ({ day, calls }));
}

/** From one hour before the first call to one after the last, and never a narrow piece of a day. */
export function hoursOf(calls: readonly { at: string }[]): { first: number; last: number } {
  const hours = calls.map(({ at }) => hourAt(at));
  const first = Math.max(0, Math.floor(Math.min(...hours)) - 1);
  const last = Math.min(24, Math.ceil(Math.max(...hours)) + 1);
  const end = Math.min(24, Math.max(last, first + LEAST_HOURS));
  return { first: Math.min(first, end - LEAST_HOURS), last: end };
}

/**
 * Calls at the same time move sideways, in their order, and stay between the edges. `hidden` is
 * how many have no room even then.
 */
export function placesIn(
  wanted: readonly number[],
  left: number,
  right: number,
): { places: number[]; hidden: number } {
  const fits = (edge: number) => Math.floor((edge - left) / CLOSEST) + 1;
  const isFull = wanted.length > fits(right);
  const end = isFull ? right - MORE_WIDTH : right;
  const shown = wanted.slice(0, isFull ? Math.max(1, fits(end)) : undefined);
  const apart = Math.min(APART, (end - left) / Math.max(1, shown.length - 1));
  const places = shown.map((place) => Math.max(left, place));
  for (let index = 1; index < places.length; index++) {
    places[index] = Math.max(places[index] ?? 0, (places[index - 1] ?? 0) + apart);
  }
  let limit = end;
  for (let index = places.length - 1; index >= 0; index--) {
    places[index] = Math.min(places[index] ?? 0, limit);
    limit = (places[index] ?? 0) - apart;
  }
  return { places, hidden: wanted.length - shown.length };
}
