import { useCallback, useSyncExternalStore } from "react";

/** Only for what styles cannot do, such as not loading what a phone has no room for. */
export function useMedia(query: string): boolean {
  const subscribe = useCallback(
    (listener: () => void) => {
      const media = window.matchMedia(query);
      media.addEventListener("change", listener);
      return () => media.removeEventListener("change", listener);
    },
    [query],
  );
  return useSyncExternalStore(subscribe, () => window.matchMedia(query).matches);
}

/** The width at which the styles change to one column. */
export function useIsPhone(): boolean {
  return useMedia("(max-width: 760px)");
}
