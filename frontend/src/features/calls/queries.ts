import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";

export const CALLS_KEY = ["calls"] as const;

export function callQuery(id: string) {
  return queryOptions({
    queryKey: [...CALLS_KEY, "detail", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/calls/{call_id}", { path: { call_id: id }, signal }),
  });
}
