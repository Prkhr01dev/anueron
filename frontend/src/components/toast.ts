import { announce } from "../app/announce.ts";

export interface Toast {
  id: number;
  text: string;
}

let shown: Toast | null = null;
let count = 0;
const listeners = new Set<() => void>();

function show(next: Toast | null): void {
  shown = next;
  listeners.forEach((listener) => listener());
}

/** Says briefly that something worked, and reads it out. `focusId` is as for `announce`. */
export function toast(text: string, focusId?: string): void {
  count += 1;
  show({ id: count, text });
  announce(text, focusId);
}

/** For the component that draws it. */
export const toastStore = {
  hide: () => show(null),
  current: () => shown,
  subscribe: (listener: () => void) => {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
};
