import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";
import { isSignedOut, isWorthRetrying } from "./errors.ts";

export const SESSION_KEY = ["session"] as const;

/** Shows the sign-in page and drops everything the last person could see. */
export function forgetUser(client: QueryClient): void {
  client.setQueryData(SESSION_KEY, null);
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== SESSION_KEY[0] });
}

export function createQueryClient(): QueryClient {
  const onError = (error: unknown) => {
    if (isSignedOut(error)) forgetUser(client);
  };
  // "always": fail at once when offline. The default would hold an approval or a paid call back
  // and send it by itself when the network returns.
  const networkMode = "always";
  const client = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      queries: {
        networkMode,
        staleTime: 10_000,
        retry: (failures, error) => failures < 2 && isWorthRetrying(error),
      },
      mutations: { networkMode, retry: false },
    },
  });
  return client;
}
