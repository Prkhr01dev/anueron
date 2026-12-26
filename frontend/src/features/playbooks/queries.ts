import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";

export const PLAYBOOKS_KEY = ["playbooks"] as const;

export const playbooksQuery = queryOptions({
  queryKey: [...PLAYBOOKS_KEY, "list"],
  queryFn: ({ signal }) => api("get", "/api/v1/playbooks", { signal }),
});

export function playbookQuery(id: string) {
  return queryOptions({
    queryKey: [...PLAYBOOKS_KEY, "detail", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/playbooks/{playbook_id}", { path: { playbook_id: id }, signal }),
  });
}
