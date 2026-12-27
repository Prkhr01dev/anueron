import { useSyncExternalStore, type AnchorHTMLAttributes, type MouseEvent } from "react";
import { createHistory } from "./history.ts";

const appHistory = createHistory(window);
let hasNavigated = false;

export const askBeforeLeaving = appHistory.guard;

/** What belongs to this visit of a page, such as how far down a list it is. Not in the address. */
export const { keep: keepHere, kept: keptHere, forget: forgetHere } = appHistory;

export function navigate(to: string, options?: { replace?: boolean }): void {
  hasNavigated = true;
  appHistory.navigate(to, options);
}

/** Only a page reached by a link takes the focus, not the first one the browser opens. */
export function cameFromLink(): boolean {
  return hasNavigated;
}

export function usePath(): string {
  return useSyncExternalStore(appHistory.subscribe, () => appHistory.shown().pathname);
}

/** The path with every choice in it. */
export function useAddress(): string {
  return useSyncExternalStore(appHistory.subscribe, () => {
    const { pathname, search } = appHistory.shown();
    return pathname + search;
  });
}

/** A choice kept in the address, so Back and a shared link both restore it. "" when absent. */
export function useSearchParam(name: string): [string, (value: string) => void] {
  const search = useSyncExternalStore(appHistory.subscribe, () => appHistory.shown().search);
  return [
    new URLSearchParams(search).get(name) ?? "",
    (value) => changeSearchParams({ [name]: value }),
  ];
}

const OPENED = "opened";

/**
 * What is open over the page, by its ID in the address. Opening adds a step, so Back closes it.
 * Closing goes back too, except after a link that came from elsewhere.
 */
export function useOpened(name: string): {
  id: string;
  open: (id: string) => void;
  close: () => void;
} {
  const [id] = useSearchParam(name);
  return {
    id,
    open: (next) => {
      navigate(addressWith({ [name]: next }));
      keepHere(OPENED, name);
    },
    close: () => {
      if (keptHere(OPENED) === name) history.back();
      else changeSearchParams({ [name]: "" });
    },
  };
}

/** Several choices at once. "" takes one out of the address. */
export function changeSearchParams(values: Record<string, string>): void {
  navigate(addressWith(values), { replace: true });
}

function addressWith(values: Record<string, string>): string {
  const params = new URLSearchParams(location.search);
  for (const [name, value] of Object.entries(values)) {
    if (value) params.set(name, value);
    else params.delete(name);
  }
  const query = params.toString();
  return location.pathname + (query && `?${query}`);
}

interface LinkProps extends AnchorHTMLAttributes<HTMLAnchorElement> {
  href: string;
}

export function Link({ href, ...props }: LinkProps) {
  function follow(event: MouseEvent) {
    const opensElsewhere = event.metaKey || event.ctrlKey || event.shiftKey || event.altKey;
    if (opensElsewhere || event.button !== 0) return;
    event.preventDefault();
    navigate(href);
  }
  return <a href={href} onClick={follow} {...props} />;
}
