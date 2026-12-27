import { queryOptions, useQueries, type UseQueryResult } from "@tanstack/react-query";
import { api, type Schemas } from "../../api/client.ts";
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

interface Setup {
  /** Undefined until all of it is known, so that no step shows as open by mistake. */
  steps: Step[] | undefined;
  /** Why the steps are not known. The chat works without them. */
  error: Error | null;
  isFetching: boolean;
  refetch: () => void;
}

export function useSetup(): Setup {
  const queries = useQueries({
    queries: [playbooksQuery, hasContactsQuery, hasCallsQuery(true), hasCallsQuery(false)],
  });
  const steps = knownSteps(queries);
  const failed = queries.filter(({ error }) => error !== null);
  return {
    steps,
    error: steps ? null : (failed[0]?.error ?? null),
    isFetching: failed.some(({ isFetching }) => isFetching),
    refetch: () => {
      for (const query of failed) void query.refetch();
    },
  };
}

type Known<Data> = Pick<UseQueryResult<Data>, "data">;

function knownSteps([playbooks, contacts, tests, others]: readonly [
  Known<Schemas["PlaybookSummary"][]>,
  Known<boolean>,
  Known<boolean>,
  Known<boolean>,
]): Step[] | undefined {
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
