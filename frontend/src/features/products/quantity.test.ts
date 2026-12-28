import assert from "node:assert/strict";
import { test } from "node:test";
import { largestByUnit } from "./quantity.ts";

const product = (unit: string, available: number) => ({ unit, available });

test("a quantity is compared only with others of the same unit", () => {
  const products = [
    product("piece", 9),
    product("metre", 400),
    product("piece", 60),
    product("metre", 12),
  ];
  assert.deepEqual(
    [...largestByUnit(products)],
    [
      ["piece", 60],
      ["metre", 400],
    ],
  );
});

test("nothing to compare gives no bar", () => {
  assert.equal(largestByUnit([]).size, 0);
  assert.equal(largestByUnit([product("piece", 9), product("pair", 3)]).size, 0);
  assert.equal(largestByUnit([product("piece", 0), product("piece", 0)]).size, 0);
});
