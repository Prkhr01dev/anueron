import { queryOptions, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { api, type User } from "../../api/client.ts";
import { isSignedOut } from "../../api/errors.ts";
import { forgetData, forgetUser, SESSION_KEY } from "../../api/queryClient.ts";
import { useSubmit } from "../../api/useSubmit.ts";

async function currentUser(signal: AbortSignal): Promise<User | null> {
  try {
    return await api("get", "/api/v1/session", { signal });
  } catch (error) {
    if (isSignedOut(error)) return null;
    throw error;
  }
}

/** Another tab can sign somebody else in, or the same person with another role. */
function forgetIfChanged(client: QueryClient, now: User | null): void {
  const before = client.getQueryData<User | null>(SESSION_KEY);
  if (before?.id !== now?.id || before?.role !== now?.role) forgetData(client);
}

export const sessionQuery = queryOptions({
  queryKey: SESSION_KEY,
  queryFn: async ({ client, signal }) => {
    const user = await currentUser(signal);
    forgetIfChanged(client, user);
    return user;
  },
  // However fresh the answer is: the other lists ask again then, with whatever cookie there is.
  refetchOnWindowFocus: "always",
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

export function useSignOut() {
  const client = useQueryClient();
  return useSubmit({
    send: () => api("delete", "/api/v1/session"),
    onSuccess: () => forgetUser(client),
  });
}
