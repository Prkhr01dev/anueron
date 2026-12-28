import assert from "node:assert/strict";
import { before, test } from "node:test";
import { createQueryClient, forgetUser } from "../api/queryClient.ts";
import { notify, refuse, toast, toastStore } from "./toast.ts";

before(() => {
  // The page that the words are read out in. Nothing here looks at it.
  Object.assign(globalThis, { document: { getElementById: () => null } });
});

void test("nothing is kept for whoever signs in next", () => {
  const client = createQueryClient();
  toast("Approved: Asha Stores");
  assert.equal(toastStore.current(), null, "nobody is there to see it");
  toastStore.subscribe(() => undefined);
  toast("Approved: Asha Stores");
  assert.ok(toastStore.current());
  forgetUser(client);
  assert.equal(toastStore.current(), null);
});

void test("a refusal does not look as if something had worked", () => {
  toast("Saved.");
  assert.equal(toastStore.current()?.icon, "check");
  refuse("Set what is unclear first.");
  assert.equal(toastStore.current()?.text, "Set what is unclear first.");
  assert.equal(toastStore.current()?.icon, "warning");
});

void test("only what arrived by itself has a link", () => {
  const link = { href: "/approvals", label: "Open Approvals", focusId: "request" };
  notify("2 new requests are waiting.", link);
  assert.deepEqual(toastStore.current()?.link, link);
  toast("Saved.");
  assert.equal(toastStore.current()?.link, undefined);
});
