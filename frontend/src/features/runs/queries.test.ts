import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { REFRESH_MS, runQuery } from "./queries.ts";

void test("a round asks for its progress again only while it is under way", (context) => {
  const client = new QueryClient();
  context.after(() => client.clear());
  const pause = (state: Schemas["RunState"]) => {
    const { queryKey, refetchInterval } = runQuery(state);
    client.setQueryData(queryKey, { state } as Schemas["RunSummary"]);
    const query = client.getQueryCache().find({ queryKey });
    assert.ok(query && typeof refetchInterval === "function");
    return refetchInterval(query as unknown as Parameters<typeof refetchInterval>[0]);
  };
  assert.equal(pause("live"), REFRESH_MS);
  assert.equal(pause("finished"), false);
  assert.equal(pause("stopped"), false);
});
