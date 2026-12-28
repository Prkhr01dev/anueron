const rupees = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
const count = new Intl.NumberFormat("en-IN");
const dateTime = new Intl.DateTimeFormat("en-IN", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Asia/Kolkata",
});
const time = new Intl.DateTimeFormat("en-IN", { timeStyle: "short", timeZone: "Asia/Kolkata" });
const dayTime = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  hour: "numeric",
  minute: "2-digit",
  timeZone: "Asia/Kolkata",
});
// Swedish writes a day the way the API does.
const isoDay = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Kolkata" });
const date = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeZone: "UTC" });

/** ₹4.50 from 450 */
export function formatPaise(paise: number): string {
  return rupees.format(paise / 100);
}

const wholeRupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  trailingZeroDisplay: "stripIfInteger",
});

/** ₹252 from 25200, and ₹4.50 from 450 */
export function formatRupees(paise: number): string {
  return wholeRupees.format(paise / 100);
}

/** For a field: ₹450 as 450, and ₹12.50 as 12.50, never 12.5. */
export function inField(paise: number): string {
  return (paise / 100).toFixed(paise % 100 ? 2 : 0);
}

const shortDay = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
});

const monthYear = new Intl.DateTimeFormat("en-IN", {
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});
const shortWeekday = new Intl.DateTimeFormat("en-IN", { weekday: "short", timeZone: "UTC" });
const longWeekday = new Intl.DateTimeFormat("en-IN", { weekday: "long", timeZone: "UTC" });

/** 1,50,000 */
export function formatCount(amount: number): string {
  return count.format(amount);
}

/** Units that are written the same for one and for many. */
const ABBREVIATIONS = new Set(["g", "kg", "mg", "ml", "l", "m", "cm", "pcs"]);

/** "4 pieces" from 4 and "piece". Units come from the catalogue, so only plain English ones change. */
export function formatAmount(amount: number, unit: string): string {
  const isOne = Math.abs(amount) === 1;
  const isFixed = isOne || !/^[a-z]+$/i.test(unit) || ABBREVIATIONS.has(unit.toLowerCase());
  const ending = /(s|x|ch|sh)$/i.test(unit) ? "es" : "s";
  return `${count.format(amount)} ${isFixed ? unit : unit + ending}`;
}

/** 28 Dec, 10:42 am, for lists in which the year is plain */
export function formatDayTime(iso: string): string {
  return dayTime.format(new Date(iso));
}

/** 2026-12-28, the day it is in India */
export function todayInIndia(now = new Date()): string {
  return isoDay.format(now);
}

/** 11:59 pm in India, where the day is already known */
export function formatTime(iso: string): string {
  return time.format(new Date(iso));
}

/** The time in India, whatever zone this device is in. */
export function formatDateTime(iso: string): string {
  return dateTime.format(new Date(iso));
}

/** 27 Dec 2026 from 2026-12-27, a day with no time or zone */
export function formatDate(day: string): string {
  return date.format(new Date(day));
}

/** 27 Dec, for a chart whose year is plain */
export function formatShortDay(day: string): string {
  return shortDay.format(new Date(day));
}

/** 19 – 25 Dec 2026, or one day by itself. Both are days with no time or zone. */
export function formatDayRange(first: string, last: string): string {
  return date.formatRange(new Date(first), new Date(last));
}

/** December 2026 from 2026-12 */
export function formatMonth(month: string): string {
  return monthYear.format(new Date(`${month}-01`));
}

/** From Sunday, as JavaScript numbers them. 4 January 2026 was one. */
export const WEEKDAYS = Array.from({ length: 7 }, (_, index) => {
  const day = new Date(Date.UTC(2026, 0, 4 + index));
  return { short: shortWeekday.format(day), long: longWeekday.format(day) };
});

/** "between 11 am and 12 noon" from 11 */
export function hourOfDay(hour: number): string {
  return `between ${clock(hour)} and ${clock(hour + 1)}`;
}

/** 6 pm from 18 */
export function clock(hour: number): string {
  if (hour % 24 === 0) return "12 midnight";
  if (hour === 12) return "12 noon";
  return `${hour % 12} ${hour < 12 ? "am" : "pm"}`;
}

/** 1 min 05 s, or 22 s */
export function formatDuration(ms: number): string {
  const seconds = Math.round(ms / 1000);
  const minutes = Math.floor(seconds / 60);
  if (!minutes) return `${seconds} s`;
  return seconds % 60
    ? `${minutes} min ${String(seconds % 60).padStart(2, "0")} s`
    : `${minutes} min`;
}

/** 01:23, a position in a recording */
export function formatPosition(ms: number): string {
  const seconds = Math.floor(ms / 1000);
  return [Math.floor(seconds / 60), seconds % 60]
    .map((part) => String(part).padStart(2, "0"))
    .join(":");
}

/** +40 or −3. Stock only moves by whole numbers, never by zero. */
export function formatChange(change: number): string {
  return change < 0 ? `−${-change}` : `+${change}`;
}

/** "Needed by" from needed_by. Playbooks and actions name their own keys. */
export function humanise(key: string): string {
  const words = key.replace(/[_-]+/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}
