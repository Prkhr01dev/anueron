import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { hadLink, takeLinkToken } from "./linkToken.ts";

afterEach(() => {
  Reflect.deleteProperty(globalThis, "location");
  Reflect.deleteProperty(globalThis, "history");
});

/** The addresses that replaced the opened one in the history. */
function open(pathname: string, hash: string): string[] {
  const replaced: string[] = [];
  const replaceState = (_: unknown, __: string, address: string) => void replaced.push(address);
  Object.assign(globalThis, {
    location: { pathname, hash },
    history: { state: null, replaceState },
  });
  return replaced;
}

void test("a token leaves the address and stays with the page it was made for", () => {
  const replaced = open("/reset-password", "#token=abc-123_x");
  assert.deepEqual(takeLinkToken(), { path: "/reset-password", token: "abc-123_x" });
  assert.deepEqual(replaced, ["/reset-password?opened=link"]);
  assert.ok(hadLink("?opened=link"));
});

void test("an address without a token is left alone", () => {
  for (const hash of ["", "#other", "#token="]) {
    const replaced = open("/reset-password", hash);
    assert.equal(takeLinkToken(), null);
    assert.deepEqual(replaced, []);
    assert.ok(!hadLink(""));
  }
});
