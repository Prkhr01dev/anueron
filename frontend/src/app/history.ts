/** The parts of `window` that this needs, so a test can stand in for the browser. */
interface Browser {
  readonly history: Pick<History, "state" | "pushState" | "replaceState" | "go">;
  readonly location: Pick<Location, "pathname" | "search" | "href">;
  addEventListener: (type: "popstate", listener: () => void) => void;
}

interface Address {
  pathname: string;
  search: string;
}

/** Asks the person. Calling `leave` goes where they were heading. Not calling it stays. */
export type AskToLeave = (leave: () => void) => void;

/**
 * Where the app is. Back changes the browser's address before anyone can object, so the address on
 * screen is kept here, and every history entry holds its position to find the way back.
 */
export function createHistory(browser: Browser) {
  const { history, location } = browser;
  const listeners = new Set<() => void>();
  let shown = currentAddress();
  let position = positionOf(history.state) ?? 0;
  let ask: AskToLeave | null = null;
  let allowed: number | null = null;
  /** By history entry and name. The browser keeps a copy with the entry, for after a reload. */
  const kept = new Map<number, Map<string, unknown>>();

  recall();
  save();
  browser.addEventListener("popstate", onPopState);

  function currentAddress(): Address {
    return { pathname: location.pathname, search: location.search };
  }

  /** What the browser kept with this entry, unless it is still here. */
  function recall(): void {
    if (!kept.has(position)) kept.set(position, keptIn(history.state));
  }

  function save(): void {
    // While somebody is asked whether to leave, the browser is at another entry for a moment.
    const at = positionOf(history.state);
    if (at !== null && at !== position) return;
    history.replaceState({ position, kept: Object.fromEntries(kept.get(position) ?? []) }, "");
  }

  function show(newPosition: number): void {
    position = newPosition;
    recall();
    allowed = null;
    shown = currentAddress();
    for (const listener of listeners) listener();
  }

  function onPopState(): void {
    const target = positionOf(history.state);
    if (target === null) {
      // A link within the page, such as "Skip to content", added an entry of its own.
      history.replaceState({ position: position + 1 }, "");
      forgetFrom(position + 1);
      show(position + 1);
      return;
    }
    const steps = target - position;
    if (steps === 0) return;
    if (ask && target !== allowed && location.pathname !== shown.pathname) {
      history.go(-steps);
      ask(() => {
        allowed = target;
        history.go(steps);
      });
      return;
    }
    show(target);
  }

  function open(to: string, replace: boolean): void {
    const next = replace ? position : position + 1;
    if (replace) history.replaceState({ position: next }, "", to);
    else history.pushState({ position: next }, "", to);
    if (replace) kept.delete(next);
    else forgetFrom(next);
    show(next);
  }

  /** A new entry takes the place of all that came after the one before it. */
  function forgetFrom(first: number): void {
    for (const each of kept.keys()) if (each >= first) kept.delete(each);
  }

  return {
    shown: (): Address => shown,

    subscribe: (listener: () => void): (() => void) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },

    navigate: (to: string, { replace = false } = {}): void => {
      const isLeaving = new URL(to, location.href).pathname !== shown.pathname;
      if (ask && isLeaving) ask(() => open(to, replace));
      else open(to, replace);
    },

    /** Something for the address on screen, until it is replaced. Back finds it again. */
    keep: (name: string, value: unknown): void => {
      const here = kept.get(position) ?? new Map<string, unknown>();
      const key = digest(name);
      // Asked for at every drawing, and browsers refuse to save too often.
      if (JSON.stringify(here.get(key)) === JSON.stringify(value)) return;
      kept.set(position, here.set(key, value));
      save();
    },

    /** After a reload it may come from an older version of the app, so check its shape. */
    kept: (name: string): unknown => kept.get(position)?.get(digest(name)),

    forget: (name: string): void => {
      if (kept.get(position)?.delete(digest(name))) save();
    },

    /** Until the returned function is called, nobody leaves this page without being asked. */
    guard: (newAsk: AskToLeave): (() => void) => {
      ask = newAsk;
      return () => {
        if (ask === newAsk) ask = null;
      };
    },
  };
}

function positionOf(state: unknown): number | null {
  const isOurs = typeof state === "object" && state !== null && "position" in state;
  return isOurs && typeof state.position === "number" ? state.position : null;
}

function keptIn(state: unknown): Map<string, unknown> {
  const isOurs = typeof state === "object" && state !== null && "kept" in state;
  return new Map(isOurs && state.kept ? Object.entries(state.kept) : []);
}

/** A name can hold what somebody searched for, and the browser writes this to its disk. */
function digest(name: string): string {
  let hash = 0;
  for (const character of name) hash = (Math.imul(hash, 31) + (character.codePointAt(0) ?? 0)) | 0;
  return (hash >>> 0).toString(36);
}
