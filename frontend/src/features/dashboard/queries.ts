import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { daysOf, type Days } from "../../components/period.ts";
import { todayInIndia } from "../../format.ts";
import { PROPOSALS_KEY } from "../approvals/queries.ts";
import { CALLS_KEY } from "../calls/queries.ts";
import { CONTACTS_KEY } from "../contacts/queries.ts";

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

/** As many as the first panel has room for. */
const WAITING_SHOWN = 4;

/** The newest requests that wait, whatever days the page shows. */
export const newestWaitingQuery = queryOptions({
  queryKey: [...PROPOSALS_KEY, "waiting", WAITING_SHOWN],
  queryFn: ({ signal }) =>
    api("get", "/api/v1/proposals", { query: { is_open: true, limit: WAITING_SHOWN }, signal }),
  staleTime: 0,
  refetchInterval: REFRESH_MS,
});

/** The most that the server gives at once. */
const LIMIT = 100;

/** Never the calls or requests of the choice before: put together, they would say wrong things. */
function listFreshness({ days }: Scope) {
  return { ...freshness(days.last === todayInIndia()), placeholderData: undefined };
}

/** The newest calls that the figures count. */
export function callsQuery(scope: Scope) {
  const query = { ...filtersOf(scope), outcome: "attempted" as const, limit: LIMIT };
  return queryOptions({
    queryKey: [...CALLS_KEY, "of-days", query],
    queryFn: ({ signal }) => api("get", "/api/v1/calls", { query, signal }),
    ...listFreshness(scope),
  });
}

/** What came of those calls. */
export function requestsQuery(scope: Scope) {
  const query = { ...filtersOf(scope), limit: LIMIT };
  return queryOptions({
    queryKey: [...PROPOSALS_KEY, "of-days", query],
    queryFn: ({ signal }) => api("get", "/api/v1/proposals", { query, signal }),
    ...listFreshness(scope),
  });
}

/** Who called for the first time on these days, whatever they called about. */
export function newContactsQuery({ days }: Scope) {
  const query = { first_call_from: days.first, first_call_to: days.last, limit: LIMIT };
  return queryOptions({
    queryKey: [...CONTACTS_KEY, "new", query],
    queryFn: ({ signal }) => api("get", "/api/v1/contacts", { query, signal }),
    ...freshness(false),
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
