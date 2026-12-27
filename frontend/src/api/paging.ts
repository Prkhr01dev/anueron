import { remember, remembered } from "../remembered.ts";

/** How many rows a page can have. */
export const SIZES = [10, 25, 50] as const;
export type Size = (typeof SIZES)[number];

const DEFAULT_SIZE: Size = 25;
const SETTING = "rows";

/** Where somebody is in a list: how they came here, one cursor for each page after the first. */
export interface Place {
  size: Size;
  cursors: readonly string[];
}

/** One size for every list, kept on this device. */
export function usualSize(): Size {
  return sizeFrom(Number(remembered(SETTING))) ?? DEFAULT_SIZE;
}

export function rememberSize(size: Size): void {
  remember(SETTING, String(size));
}

export function sizeFrom(value: number): Size | null {
  return SIZES.find((size) => size === value) ?? null;
}

export function firstPage(size: Size): Place {
  return { size, cursors: [] };
}

export function pageNumber({ cursors }: Place): number {
  return cursors.length + 1;
}

/** The cursor comes from the page on the screen, so rows that moved up from it are not skipped. */
export function pageAfter({ size, cursors }: Place, cursor: string): Place {
  return { size, cursors: [...cursors, cursor] };
}

export function pageBefore({ size, cursors }: Place): Place {
  return { size, cursors: cursors.slice(0, -1) };
}

/** The same list goes on where it was. Another one, such as with a new filter, starts at page 1. */
export function placeIn(list: string, at: { list: string; place: Place }): Place {
  return at.list === list ? at.place : firstPage(at.place.size);
}

/** Back one page once the last rows of this one were approved, deleted or no longer match. */
export function placeWith(place: Place, count: number): Place {
  return count === 0 && place.cursors.length > 0 ? pageBefore(place) : place;
}

/** What the server is asked for. */
export function requestFor({ size, cursors }: Place): { limit: Size; before?: string } {
  const before = cursors.at(-1);
  return before ? { limit: size, before } : { limit: size };
}

/** The numbers of the rows on a page. */
export function rowsOn(page: number, size: Size, count: number): { first: number; last: number } {
  const first = (page - 1) * size + 1;
  return { first, last: first + count - 1 };
}

/** Whether there is anything to choose: not while all rows fit on one page of the smallest size. */
export function hasPages(page: number, count: number, hasNext: boolean): boolean {
  return page > 1 || hasNext || count > SIZES[0];
}

/** What a history entry kept, if it still has the shape that this version of the app expects. */
export function keptPlace(value: unknown): Place | null {
  if (typeof value !== "object" || value === null) return null;
  const { size, cursors } = value as Partial<Place>;
  const isPlace =
    typeof size === "number" &&
    sizeFrom(size) !== null &&
    Array.isArray(cursors) &&
    cursors.every((cursor) => typeof cursor === "string");
  return isPlace ? (value as Place) : null;
}

/** A list that has become shorter may no longer have the page that was open. */
export function existingPage(page: number, size: Size, total: number): number {
  return Math.min(page, Math.max(1, Math.ceil(total / size)));
}
