import assert from "node:assert/strict";
import { test } from "node:test";
import { refusalOf } from "./file.ts";

void test("a file is refused at once only when no server could read it", () => {
  assert.equal(refusalOf({ name: "Shops.XLSX", size: 10 }), null);
  assert.equal(refusalOf({ name: "shops.docx", size: 10 }), "unsupported");
  assert.equal(refusalOf({ name: "shops.csv", size: 2_000_000 }), null);
  assert.equal(refusalOf({ name: "shops.csv", size: 2_000_001 }), "tooLarge");
});
