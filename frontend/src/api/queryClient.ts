import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";
import { isSignedOut, isWorthRetrying } from "./errors.ts";

export const SESSION_KEY = ["session"] as const;

const forgetters: (() => void)[] = [];

/** For what is kept outside the cache and can name somebody's contacts. */
export function onForget(forget: () => void): void {
  forgetters.push(forget);
}

/** Drops everything the last person could see. */
export function forgetData(client: QueryClient): void {
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== SESSION_KEY[0] });
  for (const forget of forgetters) forget();
}

/** Shows the sign-in page too. */
export function forgetUser(client: QueryClient): void {
  client.setQueryData(SESSION_KEY, null);
  forgetData(client);
}

/** All tabs share one cookie. When the person changes in one, the others ask who it is now. */
export function followOtherTabs(client: QueryClient): void {
  const tabs = new BroadcastChannel("session");
  tabs.onmessage = () => void client.invalidateQueries({ queryKey: SESSION_KEY });
  onForget(() => tabs.postMessage(null));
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
