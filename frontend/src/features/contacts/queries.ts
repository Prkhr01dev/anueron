import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";

export const CONTACTS_KEY = ["contacts"] as const;

/** Null when there is no such contact here. */
export function contactQuery(id: string) {
  return queryOptions({
    queryKey: [...CONTACTS_KEY, "one", id],
    queryFn: async ({ signal }) => {
      const { items } = await api("get", "/api/v1/contacts", { query: { id: [id] }, signal });
      return items[0] ?? null;
    },
  });
}

/** Every time this person asked for no more calls. */
export function optOutsQuery(id: string) {
  return queryOptions({
    queryKey: [...CONTACTS_KEY, "opt-outs", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/contacts/{contact_id}/opt-outs", { path: { contact_id: id }, signal }),
  });
}
