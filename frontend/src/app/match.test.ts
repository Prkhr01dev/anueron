import assert from "node:assert/strict";
import { test } from "node:test";
import { href, match } from "./match.ts";

test("a path matches only its own pattern", () => {
  assert.deepEqual(match("/calls", "/calls"), {});
  assert.deepEqual(match("/calls", "/calls/"), {});
  assert.deepEqual(match("/calls/:id", "/calls/7"), { id: "7" });
  assert.deepEqual(match("/a/:b/c/:d", "/a/1/c/2"), { b: "1", d: "2" });
  assert.equal(match("/calls/:id", "/calls"), null);
  assert.equal(match("/calls/:id", "/calls/"), null);
  assert.equal(match("/calls/:id", "/calls/7/more"), null);
  assert.equal(match("/calls/:id", "/orders/7"), null);
});

test("a broken escape in the address is not a match, and not a crash", () => {
  assert.equal(match("/calls/:id", "/calls/%E0%A4%A"), null);
});

test("a parameter cannot add another path segment", () => {
  const path = href("/calls/:id", { id: "a/b?c" });
  assert.equal(path, "/calls/a%2Fb%3Fc");
  assert.deepEqual(match("/calls/:id", path), { id: "a/b?c" });
});
