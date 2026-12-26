import { useEffect, useState } from "react";

/** What a link such as `/sign-up#token=...` brought. It counts only on the page it was made for. */
export interface LinkToken {
  path: string;
  token: string;
}

/**
 * Takes the token out of the address and removes it from the address bar and history.
 * A fragment never reaches a server, so the token stays out of logs too.
 */
export function takeLinkToken(): LinkToken | null {
  const token = new URLSearchParams(location.hash.slice(1)).get("token");
  if (!token) return null;
  history.replaceState(history.state, "", location.pathname);
  return { path: location.pathname, token };
}

/** A second link opened in the same tab changes only the fragment, so the page does not reload. */
export function useLinkToken(first: LinkToken | null): string | null {
  const [link, setLink] = useState(first);
  useEffect(() => {
    const takeNext = () => {
      const next = takeLinkToken();
      if (next) setLink(next);
    };
    window.addEventListener("hashchange", takeNext);
    return () => window.removeEventListener("hashchange", takeNext);
  }, []);
  return link?.path === location.pathname ? link.token : null;
}
