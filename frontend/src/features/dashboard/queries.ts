import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { daysOf, type Days } from "../../components/period.ts";
import { todayInIndia } from "../../format.ts";
import { PROPOSALS_KEY } from "../approvals/queries.ts";
import { CALLS_KEY } from "../calls/queries.ts";

const REFRESH_MS = 60_000;
export const DASHBOARD_KEY = ["dashboard"] as const;

/** What every number on the page is counted with. */
export interface Scope {
  days: Days;
  playbook: string | null;
  direction: Schemas["CallSummary"]["direction"] | null;
}

/** As every request of the page sends them, and the Excel file of its results. */
export function filtersOf({ days, playbook, direction }: Scope) {
  return { from: days.first, to: days.last, playbook, direction };
}

/** The same for each section: old numbers stay, dimmed, while a changed filter loads. */
function freshness(isLive: boolean) {
  return {
    // A decision made a moment ago must already count.
    staleTime: 0,
    placeholderData: keepPreviousData,
    refetchInterval: isLive ? REFRESH_MS : (false as const),
  };
}

/** Stock goes at the pace of the last 7 days, whatever period the page shows. */
export function attentionQuery() {
  const { first, last } = daysOf("7d");
  return queryOptions({
    queryKey: [...DASHBOARD_KEY, "attention", first, last],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/analytics/attention", { query: { from: first, to: last }, signal }),
    ...freshness(true),
  });
}

export function callFiguresQuery(scope: Scope) {
  const query = filtersOf(scope);
  return queryOptions({
    queryKey: [...DASHBOARD_KEY, "calls", query],
    queryFn: ({ signal }) => api("get", "/api/v1/analytics", { query, signal }),
    ...freshness(scope.days.last === todayInIndia()),
  });
}

/** The most that the server gives at once, and far more than a few calls lead to. */
const LIMIT = 100;

/** Never the calls or requests of the choice before: put together, they would say wrong things. */
function fewFreshness({ days }: Scope) {
  return { ...freshness(days.last === todayInIndia()), placeholderData: undefined };
}

export function fewCallsQuery(scope: Scope) {
  const query = { ...filtersOf(scope), outcome: "attempted" as const, limit: LIMIT };
  return queryOptions({
    queryKey: [...CALLS_KEY, "few", query],
    queryFn: ({ signal }) => api("get", "/api/v1/calls", { query, signal }),
    ...fewFreshness(scope),
  });
}

/** What came of those calls. */
export function fewRequestsQuery(scope: Scope) {
  const query = { ...filtersOf(scope), limit: LIMIT };
  return queryOptions({
    queryKey: [...PROPOSALS_KEY, "few", query],
    queryFn: ({ signal }) => api("get", "/api/v1/proposals", { query, signal }),
    ...fewFreshness(scope),
  });
}

export function productsQuery(scope: Scope) {
  const query = filtersOf(scope);
  return queryOptions({
    queryKey: [...DASHBOARD_KEY, "products", query],
    queryFn: ({ signal }) => api("get", "/api/v1/analytics/products", { query, signal }),
    ...freshness(false),
  });
}

export function findingsQuery(scope: Scope) {
  const query = filtersOf(scope);
  return queryOptions({
    queryKey: [...DASHBOARD_KEY, "findings", query],
    queryFn: ({ signal }) => api("get", "/api/v1/analytics/findings", { query, signal }),
    ...freshness(false),
  });
}

export function peopleQuery(scope: Scope) {
  const query = filtersOf(scope);
  return queryOptions({
    queryKey: [...DASHBOARD_KEY, "people", query],
    queryFn: ({ signal }) => api("get", "/api/v1/analytics/people", { query, signal }),
    ...freshness(false),
  });
}

export function qualityQuery(scope: Scope) {
  const query = filtersOf(scope);
  return queryOptions({
    queryKey: [...DASHBOARD_KEY, "quality", query],
    queryFn: ({ signal }) => api("get", "/api/v1/analytics/quality", { query, signal }),
    ...freshness(false),
  });
}

type List = "/calls" | "/orders" | "/approvals";

/** The list behind a number: the same filters, and what the number itself adds to them. */
export function listOf(
  list: List,
  scope: Scope,
  extra: Record<string, string | number> = {},
): string {
  return urlOf(list, { query: { ...filtersOf(scope), ...extra } });
}

/** Decisions count on the day they were made, not on the day of the call. */
export function decidedListOf(scope: Scope, extra: Record<string, string>): string {
  const { from, to, ...others } = filtersOf(scope);
  return urlOf("/approvals", {
    query: { ...others, decided_from: from, decided_to: to, ...extra },
  });
}
