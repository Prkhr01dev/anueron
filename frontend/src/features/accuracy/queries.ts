import { queryOptions } from "@tanstack/react-query";
import { api } from "../../api/client.ts";

export const accuracyQuery = queryOptions({
  queryKey: ["accuracy"],
  queryFn: ({ signal }) => api("get", "/api/v1/accuracy", { signal }),
});
