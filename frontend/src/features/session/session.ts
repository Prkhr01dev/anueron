import { queryOptions, useQueryClient } from "@tanstack/react-query";
import { api, type User } from "../../api/client.ts";
import { isSignedOut } from "../../api/errors.ts";
import { forgetUser, SESSION_KEY } from "../../api/queryClient.ts";

async function currentUser(signal: AbortSignal): Promise<User | null> {
  try {
    return await api("get", "/api/v1/session", { signal });
  } catch (error) {
    if (isSignedOut(error)) return null;
    throw error;
  }
}

export const sessionQuery = queryOptions({
  queryKey: SESSION_KEY,
  queryFn: ({ signal }) => currentUser(signal),
});

/** Whether anyone may open a business here. The operator decides. */
export const businessSignUpQuery = queryOptions({
  queryKey: ["business-sign-up"],
  queryFn: ({ signal }) => api("get", "/api/v1/sign-up/business", { signal }),
});

/** Call after the server has set a new session cookie. */
export function useReloadSession(): () => Promise<void> {
  const client = useQueryClient();
  return async () => {
    forgetUser(client);
    await client.query({ ...sessionQuery, staleTime: 0 });
  };
}
