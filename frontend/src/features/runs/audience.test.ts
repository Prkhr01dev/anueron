import assert from "node:assert/strict";
import { test } from "node:test";
import { audienceOf, choose, type Person } from "./audience.ts";

const NO_FILTER = { q: "", kind: null };

function person(id: string): Person {
  return { id, name: null, phone_last4: "0000" };
}

const [a, b, c] = [person("a"), person("b"), person("c")];

test("an empty choice is nobody, never everyone", () => {
  assert.equal(audienceOf("filter", NO_FILTER, [a]), null);
  assert.equal(audienceOf("chosen", { q: "asha", kind: "shop" }, []), null);
});

test("only the way that is on counts", () => {
  const filter = { q: "asha", kind: "shop" } as const;
  assert.deepEqual(audienceOf("everyone", filter, [a]), {
    everyone: true,
    kind: null,
    q: null,
    contact_ids: [],
  });
  assert.deepEqual(audienceOf("filter", filter, [a]), {
    everyone: false,
    kind: "shop",
    q: "asha",
    contact_ids: [],
  });
  assert.deepEqual(audienceOf("chosen", filter, [b, a])?.contact_ids, ["a", "b"]);
});

test("people found by an earlier search stay chosen", () => {
  assert.deepEqual(choose([a], [b, c], new Set(["a", "b"])), [a, b]);
  assert.deepEqual(choose([a, b], [b, c], new Set(["a"])), [a]);
  assert.deepEqual(choose([a, b], [b, c], new Set()), [a]);
});
