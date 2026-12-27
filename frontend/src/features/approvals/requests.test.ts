import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { createQueryClient } from "../../api/queryClient.ts";
import { isOpen, requestsQuery } from "./queries.ts";

const { fetch } = globalThis;
afterEach(() => {
  globalThis.fetch = fetch;
});

interface Saved {
  id: string;
  status: string;
}

/** Answers like the server: its lists have at most 100 rows, the newest first. */
function serve(saved: readonly Saved[]): void {
  globalThis.fetch = (input) => {
    const { pathname } = new URL(input instanceof Request ? input.url : input, "http://x");
    const id = pathname.split("/").at(-1);
    if (id === "proposals") {
      const items = saved.filter(({ status }) => status === "ready").slice(0, 100);
      return Promise.resolve(Response.json({ items, next_before: "more" }));
    }
    const found = saved.find((each) => each.id === id);
    const missing = { error: { code: "not_found", message: "Proposal not found." } };
    return Promise.resolve(found ? Response.json(found) : Response.json(missing, { status: 404 }));
  };
}

void test("a card finds its requests behind 100 newer ones", async () => {
  const waiting = Array.from({ length: 150 }, (_, n) => ({ id: `r${n}`, status: "ready" }));
  serve(waiting);
  const ids = ["r0", "r99", "r100", "r149"];
  const read = await createQueryClient().query(requestsQuery(ids));
  assert.deepEqual(
    read.filter(isOpen).map(({ id }) => id),
    ids,
  );
});

void test("what was decided or deleted meanwhile is not counted as open", async () => {
  serve([
    { id: "a", status: "ready" },
    { id: "b", status: "approved" },
    { id: "c", status: "needs_review" },
  ]);
  const read = await createQueryClient().query(requestsQuery(["a", "b", "c", "gone"]));
  assert.deepEqual(
    read.map(({ id }) => id),
    ["a", "b", "c"],
  );
  assert.deepEqual(
    read.filter(isOpen).map(({ id }) => id),
    ["a", "c"],
  );
});
