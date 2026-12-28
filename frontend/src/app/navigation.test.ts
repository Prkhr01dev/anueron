import assert from "node:assert/strict";
import { test } from "node:test";
import type { Role } from "../api/client.ts";
import { groupsFor, moreFor } from "./navigation.ts";

function setUp(role: Role, isFree: boolean): string[] {
  return groupsFor(role, isFree)
    .flatMap(({ items }) => items)
    .map(({ href }) => href)
    .slice(-3);
}

test("Plans comes after Team, in the menu and under More", () => {
  assert.deepEqual(setUp("owner", true), ["/team", "/plan", "/account"]);
  assert.equal(moreFor("owner", true).at(-1)?.items.at(-1)?.href, "/plan");
});

test("unless the account is known to be free, nothing in the menu leads to Plans", () => {
  assert.deepEqual(setUp("owner", false), ["/playbooks", "/team", "/account"]);
  assert.equal(moreFor("owner", false).at(-1)?.items.at(-1)?.href, "/team");
});
