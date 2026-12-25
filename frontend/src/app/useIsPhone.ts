import { useSyncExternalStore } from "react";

/** The width at which the styles change to one column. */
const phone = window.matchMedia("(max-width: 760px)");

function subscribe(listener: () => void): () => void {
  phone.addEventListener("change", listener);
  return () => phone.removeEventListener("change", listener);
}

/** Only for what styles cannot do, such as not loading what a phone has no room for. */
export function useIsPhone(): boolean {
  return useSyncExternalStore(subscribe, () => phone.matches);
}
