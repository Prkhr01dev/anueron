import { queryOptions, useQuery } from "@tanstack/react-query";
import { api } from "../../api/client.ts";
import { OWNER } from "../../app/roles.ts";
import { useUser } from "../../app/user.ts";
import { freeNoteOf } from "./state.ts";

export const planQuery = queryOptions({
  queryKey: ["plan"],
  queryFn: ({ signal }) => api("get", "/api/v1/plan", { signal }),
});

/** The operator's address for questions about plans, or null. */
export const contactQuery = queryOptions({
  queryKey: ["contact"],
  queryFn: ({ signal }) => api("get", "/api/v1/contact", { signal }),
});

/** Where a call round would name its cost. */
export function useFreeNote(): string | null {
  return freeNoteOf(useQuery(planQuery).data);
}

/** For the menu, which leads to the plans only then. False until the answer is known. */
export function useIsFreeOwner(): boolean {
  const isOwner = OWNER.includes(useUser().role);
  const { data } = useQuery({ ...planQuery, enabled: isOwner });
  return isOwner && data?.kind === "free";
}
