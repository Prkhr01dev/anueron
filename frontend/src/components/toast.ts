import { onForget } from "../api/queryClient.ts";
import { announce } from "../app/announce.ts";

export interface Toast {
  id: number;
  text: string;
  icon: "check" | "warning" | "bell";
  link?: ToastLink;
}

interface ToastLink {
  href: string;
  label: string;
  /** Takes the focus once the link was followed, as for `announce`. */
  focusId: string;
}

let shown: Toast | null = null;
let count = 0;
const listeners = new Set<() => void>();

function show(next: Toast | null): void {
  shown = next;
  listeners.forEach((listener) => listener());
}

onForget(() => show(null));

/** Says briefly that something worked, and reads it out. `focusId` is as for `announce`. A link leads to what came of it. */
export function toast(text: string, focusId?: string, link?: ToastLink): void {
  say(text, "check", focusId, link);
}

/** Says briefly why a key did nothing, or that something failed. */
export function refuse(text: string, link?: ToastLink): void {
  say(text, "warning", undefined, link);
}

/** Says that something arrived by itself, with a way to it. */
export function notify(text: string, link: ToastLink): void {
  say(text, "bell", undefined, link);
}

function say(text: string, icon: Toast["icon"], focusId?: string, link?: ToastLink): void {
  // An answer can come after its person has signed out. The next one must not see it.
  if (listeners.size === 0) return;
  count += 1;
  show({ id: count, text, icon, ...(link && { link }) });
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
