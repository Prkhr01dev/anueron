import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";

export const usersQuery = queryOptions({
  queryKey: ["users"],
  queryFn: ({ signal }) => api("get", "/api/v1/users", { signal }),
});

export const invitationsQuery = queryOptions({
  queryKey: ["invitations"],
  queryFn: ({ signal }) => api("get", "/api/v1/invitations", { signal }),
});
