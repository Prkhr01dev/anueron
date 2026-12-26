import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { remember, remembered } from "../../remembered.ts";
import { rememberImport, savedImport } from "./savedImports.ts";

const saved = { kind: "products", rows: 2, leftOut: 3 } as const;

beforeEach(() => remember("imports", "{}"));

test("an import stays known, for its own reply only", () => {
  rememberImport("reply-1", saved);
  assert.deepEqual(savedImport("reply-1"), saved);
  assert.equal(savedImport("reply-2"), null);
});

test("only numbers are kept, never the file's name or rows", () => {
  const imported = { ...saved, name: "asha.xlsx", reading: { rows: ["Asha"] } };
  rememberImport("reply-1", imported);
  assert.equal(remembered("imports"), JSON.stringify({ "reply-1": saved }));
});

test("the oldest are forgotten", () => {
  for (let n = 0; n <= 50; n += 1) rememberImport(`reply-${String(n)}`, saved);
  assert.equal(savedImport("reply-0"), null);
  assert.deepEqual(savedImport("reply-1"), saved);
  assert.deepEqual(savedImport("reply-50"), saved);
});

test("something unreadable counts as not known", () => {
  for (const text of ["", "[]", "null", '{"reply-1": 4}', '{"reply-1": {"kind": "other"}}']) {
    remember("imports", text);
    assert.equal(savedImport("reply-1"), null);
  }
});
