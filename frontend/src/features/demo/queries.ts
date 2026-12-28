import { infiniteQueryOptions, queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";
import { forVisitor, visitProblem } from "./problem.ts";

export const DEMO_KEY = ["demo"] as const;
const PAGE = 20;

/** The server counts each request, so coming back to the tab does not ask again. */
const SPARING = { refetchOnWindowFocus: false } as const;

export const demoCallsQuery = infiniteQueryOptions({
  ...SPARING,
  queryKey: [...DEMO_KEY, "calls"],
  queryFn: ({ pageParam, signal }) =>
    asVisitor(
      api("get", "/api/v1/demo/calls", { query: { limit: PAGE, before: pageParam }, signal }),
    ),
  initialPageParam: null as string | null,
  getNextPageParam: (page) => page.next_before,
});

export function demoCallQuery(id: string) {
  return queryOptions({
    ...SPARING,
    queryKey: [...DEMO_KEY, "call", id],
    queryFn: ({ signal }) =>
      asVisitor(api("get", "/api/v1/demo/calls/{call_id}", { path: { call_id: id }, signal })),
  });
}

/**
 * Trades the key of the private link for a cookie. `visit` only tells two links apart: the key is a
 * credential, so it stays out of the query's own key. Repeating the request changes nothing.
 */
export function visitQuery(visit: number, key: string) {
  return queryOptions({
    ...SPARING,
    queryKey: [...DEMO_KEY, "visit", visit],
    queryFn: async () => {
      try {
        await api("post", "/api/v1/demo/visit", { body: { key }, savesNothing: true });
      } catch (error) {
        throw visitProblem(error);
      }
      return true;
    },
    staleTime: "static",
    gcTime: 0,
  });
}

async function asVisitor<Answer>(request: Promise<Answer>): Promise<Answer> {
  try {
    return await request;
  } catch (error) {
    throw forVisitor(error);
  }
}
