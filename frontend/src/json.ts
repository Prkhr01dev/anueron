/** Payloads and captured values, whose form depends on the action or playbook. */
export type Json = null | boolean | number | string | Json[] | JsonObject;
export interface JsonObject {
  [key: string]: Json;
}

export function isJsonObject(value: Json): value is JsonObject {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function isDay(value: Json): value is string {
  return typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value);
}

/** The day in an address, or null when it is not one that the server accepts. */
export function dayFrom(text: string): string | null {
  // A date that does not exist, such as 31 February, would come out as another day.
  const isReal = isDay(text) && !Number.isNaN(Date.parse(text)) && dayAfter(text, 0) === text;
  return isReal && text >= "2000-01-01" && text <= "2100-01-01" ? text : null;
}

/** 2026-12-27 and -1 give 2026-12-26 */
export function dayAfter(day: string, days: number): string {
  const date = new Date(day);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/**
 * One value that has every key, with an example where any was given, so a form also knows
 * the parts that are missing. A list becomes one example item.
 */
export function shapeOf(examples: Json[]): Json {
  const given = examples.filter((example) => example !== null);
  const [first] = given;
  if (first === undefined) return null;
  if (Array.isArray(first)) {
    const items = given.filter((example) => Array.isArray(example)).flat();
    return items.length ? [shapeOf(items)] : [];
  }
  if (!isJsonObject(first)) return first;
  const objects = given.filter(isJsonObject);
  const keys = new Set(objects.flatMap((object) => Object.keys(object)));
  return Object.fromEntries(
    [...keys].map((key) => [key, shapeOf(objects.map((object) => object[key] ?? null))]),
  );
}

/** An empty value of the same form, for a new row. */
export function blankOf(shape: Json): Json {
  if (Array.isArray(shape)) return [];
  if (!isJsonObject(shape)) return null;
  return Object.fromEntries(Object.entries(shape).map(([key, part]) => [key, blankOf(part)]));
}
