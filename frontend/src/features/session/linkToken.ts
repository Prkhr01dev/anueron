import { useEffect, useState } from "react";

/** What a link such as `/sign-up#token=...` brought. It counts only on the page it was made for. */
export interface LinkToken {
  path: string;
  token: string;
}

/** Takes the place of the token in the address, so a reload still knows that a link was opened. */
const OPENED = "?opened=link";

/**
 * Takes the token out of the address and removes it from the address bar and history.
 * A fragment never reaches a server, so the token stays out of logs too. It is kept nowhere:
 * after a reload the link must be opened again.
 */
export function takeLinkToken(): LinkToken | null {
  const token = new URLSearchParams(location.hash.slice(1)).get("token");
  if (!token) return null;
  history.replaceState(history.state, "", location.pathname + OPENED);
  return { path: location.pathname, token };
}

/** Whether a link was opened here. Its token is gone after a reload. */
export function hadLink(search: string): boolean {
  return search === OPENED;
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
