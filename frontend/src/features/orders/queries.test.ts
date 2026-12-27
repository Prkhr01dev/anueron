import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryObserver } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { orderFrom, orderOfQuery } from "./queries.ts";

void test("the order of an approval is found although its request closes meanwhile", async (context) => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  context.after(() => client.clear());
  context.mock.method(globalThis, "fetch", async (_: unknown, init?: RequestInit) => {
    await new Promise((resolve) => setTimeout(resolve, 10));
    init?.signal?.throwIfAborted();
    return Response.json({ items: [{ id: "order" }], next_before: null });
  });
  const close = new QueryObserver(client, orderOfQuery("request")).subscribe(() => undefined);
  const order = orderFrom(client, {
    id: "request",
    status: "approved",
  } as Schemas["ProposalDetail"]);
  close();
  assert.equal((await order)?.id, "order");
});
