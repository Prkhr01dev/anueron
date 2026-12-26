import assert from "node:assert/strict";
import { test } from "node:test";
import { peopleToCall } from "./waiting.ts";

const shop = (id: string) => ({ id, name: id, kind: "shop" as const, phone_last4: "0000" });

void test("each person who may be called is called once", () => {
  const requests = [
    { can_call: true, contact: shop("a") },
    { can_call: true, contact: shop("a") },
    { can_call: false, contact: shop("b") },
    { can_call: false, contact: null },
    { can_call: true, contact: shop("c") },
  ];
  assert.deepEqual(
    peopleToCall(requests).map(({ id }) => id),
    ["a", "c"],
  );
});
