/**
 * Takes the token out of `/sign-up#token=...` and removes it from the address bar and history.
 * A fragment never reaches a server, so the token stays out of logs too.
 */
export function takeInvitation(): string | null {
  const token = new URLSearchParams(location.hash.slice(1)).get("token");
  if (token) history.replaceState(history.state, "", location.pathname);
  return token;
}
