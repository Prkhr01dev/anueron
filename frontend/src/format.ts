const rupees = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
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

/** 28 Dec, 10:42 am, for lists in which the year is plain */
export function formatDayTime(iso: string): string {
  return dayTime.format(new Date(iso));
}

/** 2026-12-28, the day it is in India */
export function todayInIndia(): string {
  return isoDay.format(new Date());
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

/** 1 min 23 s */
export function formatDuration(ms: number): string {
  const seconds = Math.round(ms / 1000);
  const minutes = Math.floor(seconds / 60);
  return minutes ? `${minutes} min ${seconds % 60} s` : `${seconds} s`;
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
