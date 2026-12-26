import { queryOptions, useQueries } from "@tanstack/react-query";
import { api } from "../../api/client.ts";
import { CALLS_KEY } from "../calls/queries.ts";
import { CONTACTS_KEY } from "../contacts/queries.ts";
import { playbooksQuery } from "../playbooks/queries.ts";
import { stepsFrom, type Step } from "./setup.ts";

const ONE = { limit: 1 };

const hasContactsQuery = queryOptions({
  queryKey: [...CONTACTS_KEY, "any"],
  queryFn: ({ signal }) => api("get", "/api/v1/contacts", { query: ONE, signal }),
  select: ({ items }) => items.length > 0,
});

function hasCallsQuery(is_test: boolean) {
  return queryOptions({
    queryKey: [...CALLS_KEY, "any", { is_test }],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/calls", { query: { ...ONE, is_test, outcome: "connected" }, signal }),
    select: ({ items }) => items.length > 0,
  });
}

/** Undefined until all of it is known, so that no step shows as open by mistake. */
export function useSetup(): Step[] | undefined {
  const [playbooks, contacts, tests, others] = useQueries({
    queries: [playbooksQuery, hasContactsQuery, hasCallsQuery(true), hasCallsQuery(false)],
  });
  if (!playbooks.data) return undefined;
  if (contacts.data === undefined || tests.data === undefined || others.data === undefined) {
    return undefined;
  }
  return stepsFrom({
    playbooks: playbooks.data,
    hasContacts: contacts.data,
    hasTested: tests.data,
    hasLaunched: others.data,
  });
}
