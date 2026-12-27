import assert from "node:assert/strict";
import { test } from "node:test";
import {
  existingPage,
  firstPage,
  hasPages,
  pageAfter,
  pageBefore,
  pageNumber,
  placeIn,
  placeWith,
  requestFor,
  rowsOn,
  sizeFrom,
  type Place,
  keptPlace,
} from "./paging.ts";

/** Rows named by number, newest first, answered as the server does. */
function server(count: number) {
  let rows = Array.from({ length: count }, (_, index) => count - index);
  return {
    add: (row: number) => (rows = [row, ...rows]),
    remove: (...gone: number[]) => (rows = rows.filter((row) => !gone.includes(row))),
    open(place: Place) {
      const { limit, before } = requestFor(place);
      const rest = rows.filter((row) => !before || row < Number(before));
      const items = rest.slice(0, limit);
      return { items, next: rest.length > limit ? String(items.at(-1)) : null };
    },
  };
}

/** Presses Next until it is gone. */
function walk(list: ReturnType<typeof server>, start: Place) {
  const pages = [];
  for (let place: Place | null = start; place;) {
    const { items, next } = list.open(place);
    pages.push(items);
    place = next ? pageAfter(place, next) : null;
  }
  return pages;
}

test("the first, the middle and the last page hold every row once", () => {
  const pages = walk(server(60), firstPage(25));
  assert.deepEqual(
    pages.map((rows) => rows.length),
    [25, 25, 10],
  );
  assert.deepEqual(
    pages.flat(),
    Array.from({ length: 60 }, (_, index) => 60 - index),
  );
  // Exactly full: there is no empty page after it.
  assert.equal(walk(server(50), firstPage(25)).length, 2);
});

test("back leads through the same pages", () => {
  const list = server(60);
  const first = firstPage(25);
  const second = pageAfter(first, list.open(first).next ?? "");
  const third = pageAfter(second, list.open(second).next ?? "");
  assert.equal(pageNumber(third), 3);
  assert.deepEqual(pageBefore(third), second);
  assert.deepEqual(pageBefore(second), first);
  assert.deepEqual(pageBefore(first), first);
});

test("rows that come or go meanwhile make nobody miss or repeat another", () => {
  const list = server(60);
  const first = firstPage(25);
  const second = pageAfter(first, list.open(first).next ?? "");
  const seen = list.open(second).items;
  list.add(61);
  assert.deepEqual(list.open(second).items, seen);
  // Three of the first page are approved, so the page before now ends three rows further down.
  list.remove(60, 59, 58);
  assert.deepEqual(walk(list, pageBefore(second)).flat(), [61, ...range(57, 1)]);
});

test("a changed filter starts at page 1 and keeps the size", () => {
  const at = { list: "all", place: pageAfter(firstPage(50), "11") };
  assert.equal(placeIn("all", at), at.place);
  assert.deepEqual(placeIn("only shops", at), firstPage(50));
});

test("another size starts at page 1, and only the offered sizes count", () => {
  assert.deepEqual(requestFor(pageAfter(firstPage(10), "51")), { limit: 10, before: "51" });
  assert.deepEqual(requestFor(firstPage(50)), { limit: 50 });
  assert.equal(sizeFrom(25), 25);
  for (const other of [0, 5, 100, NaN]) assert.equal(sizeFrom(other), null);
});

test("a page without rows gives way to the one before, but page 1 stays", () => {
  const list = server(26);
  const first = firstPage(25);
  const second = pageAfter(first, list.open(first).next ?? "");
  assert.equal(placeWith(second, list.open(second).items.length), second);
  list.remove(1);
  assert.deepEqual(placeWith(second, list.open(second).items.length), first);
  assert.equal(placeWith(first, 0), first);
});

test("the rows on a page are numbered through the whole list", () => {
  assert.deepEqual(rowsOn(1, 25, 25), { first: 1, last: 25 });
  assert.deepEqual(rowsOn(2, 25, 25), { first: 26, last: 50 });
  assert.deepEqual(rowsOn(3, 25, 1), { first: 51, last: 51 });
});

test("the control is there only when there is something to choose", () => {
  assert.equal(hasPages(1, 10, false), false);
  assert.equal(hasPages(1, 11, false), true);
  assert.equal(hasPages(1, 10, true), true);
  // On the way back from a page that is empty or could not be loaded.
  assert.equal(hasPages(2, 0, false), true);
});

test("a list held here goes back when it no longer has the page", () => {
  assert.equal(existingPage(3, 25, 51), 3);
  assert.equal(existingPage(3, 25, 50), 2);
  assert.equal(existingPage(2, 10, 0), 1);
});

function range(from: number, to: number): number[] {
  return Array.from({ length: from - to + 1 }, (_, index) => from - index);
}

test("a place that was kept in another shape starts at the first page", () => {
  const place = { size: 25, cursors: ["a"] };
  assert.deepEqual(keptPlace(place), place);
  for (const other of [undefined, null, 3, { size: 7, cursors: [] }, { size: 25, cursors: [1] }]) {
    assert.equal(keptPlace(other), null);
  }
});
