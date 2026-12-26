import { dayAfter } from "../json.ts";
import { lengthOf, MAX_DAYS, between } from "./period.ts";

/** The first day that the server accepts. */
const EARLIEST = "2000-01-01";

/** 2026-12 from 2026-12-27 */
export function monthOf(day: string): string {
  return day.slice(0, 7);
}

/** The same day in another month, or that month's last day when it has no such day. */
export function monthAfter(day: string, months: number): string {
  const [year = 0, month = 1, date = 1] = day.split("-").map(Number);
  const lastDate = new Date(Date.UTC(year, month + months, 0)).getUTCDate();
  const target = new Date(Date.UTC(year, month - 1 + months, Math.min(date, lastDate)));
  return target.toISOString().slice(0, 10);
}

/** Days since Monday. */
function weekdayOf(day: string): number {
  return (new Date(day).getUTCDay() + 6) % 7;
}

/** The month as rows from Monday to Sunday. Null where the week belongs to another month. */
export function weeksOf(month: string): (string | null)[][] {
  const first = `${month}-01`;
  const days: (string | null)[] = Array.from({ length: weekdayOf(first) }, () => null);
  for (let day = first; monthOf(day) === month; day = dayAfter(day, 1)) days.push(day);
  while (days.length % 7) days.push(null);
  return Array.from({ length: days.length / 7 }, (_, week) => days.slice(week * 7, week * 7 + 7));
}

/** Where a key takes the focus, or null when it is none of the calendar's keys. */
export function dayForKey(key: string, day: string): string | null {
  switch (key) {
    case "ArrowLeft":
      return dayAfter(day, -1);
    case "ArrowRight":
      return dayAfter(day, 1);
    case "ArrowUp":
      return dayAfter(day, -7);
    case "ArrowDown":
      return dayAfter(day, 7);
    case "Home":
      return dayAfter(day, -weekdayOf(day));
    case "End":
      return dayAfter(day, 6 - weekdayOf(day));
    case "PageUp":
      return monthAfter(day, -1);
    case "PageDown":
      return monthAfter(day, 1);
    default:
      return null;
  }
}

/** Keeps the focus on days that exist for the calendar. */
export function withinReach(day: string, today: string): string {
  if (day > today) return today;
  return day < EARLIEST ? EARLIEST : day;
}

/** `start` is the end that is already picked, if any: the other one must not be too far away. */
export function canPick(day: string, today: string, start: string | null): boolean {
  if (day > today || day < EARLIEST) return false;
  return start === null || lengthOf(between(start, day)) <= MAX_DAYS;
}
