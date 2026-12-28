import assert from "node:assert/strict";
import { test } from "node:test";
import { arrivedSince, countNew, newestOf, readSeen, seeAll, seeOne, unseenOf } from "./seen.ts";

/** As the server lists them: newest first, with IDs that grow with time. */
const rows = (...ids: string[]) => ids.map((id) => ({ id }));
const nothing = readSeen(null);

void test("everything is unseen until the list was opened", () => {
  const listed = rows("c", "b", "a");
  assert.deepEqual(unseenOf(listed, nothing), listed);
  const seen = seeAll(listed, nothing);
  assert.deepEqual(unseenOf(listed, seen), []);
  assert.deepEqual(unseenOf(rows("d", "c", "b"), seen), rows("d"));
});

void test("opening one request leaves the others unseen", () => {
  const seen = seeOne("b", nothing);
  assert.deepEqual(unseenOf(rows("c", "b", "a"), seen), rows("c", "a"));
  assert.equal(seeOne("b", seen), seen);
  assert.deepEqual(seeAll(rows("c"), seen), { upTo: "c", also: [] });
});

void test("a decision on the newest one brings nothing back", () => {
  const seen = seeAll(rows("c", "b"), nothing);
  // "a" was too far down before. It is old, not new.
  assert.deepEqual(unseenOf(rows("b", "a"), seen), []);
  assert.deepEqual(seeAll(rows("b", "a"), seen), seen);
  assert.equal(newestOf(rows("b", "a"), "c"), "c");
  assert.deepEqual(arrivedSince(rows("b", "a"), "c"), []);
});

void test("nothing has arrived when the page opens, and later only what is newer", () => {
  assert.deepEqual(arrivedSince(rows("b", "a"), null), []);
  assert.deepEqual(arrivedSince(rows("d", "c", "b"), "b"), rows("d", "c"));
  // The first request ever, on a page that opened without any.
  assert.deepEqual(arrivedSince(rows("a"), newestOf([])), rows("a"));
});

void test("what this device kept survives a reload, and anything unreadable counts as nothing", () => {
  const seen = seeOne("d", seeAll(rows("b"), nothing));
  assert.deepEqual(readSeen(JSON.stringify(seen)), seen);
  for (const saved of ["", "{", "7", "[]", '{"upTo":1,"also":[]}', '{"upTo":"a"}']) {
    assert.deepEqual(readSeen(saved), nothing);
  }
});

void test("the bell counts only what is new, and says when there may be more", () => {
  const items = rows("c", "b", "a");
  assert.equal(countNew({ items, next_before: null }, nothing), "3");
  assert.equal(countNew({ items, next_before: "a" }, nothing), "3+");
  assert.equal(countNew({ items, next_before: "a" }, seeOne("b", nothing)), "2");
  assert.equal(countNew({ items, next_before: "a" }, seeAll(items, nothing)), "");
});
