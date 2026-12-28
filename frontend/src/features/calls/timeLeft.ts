import { useEffect, useState } from "react";

/** From here on the page says that the call is about to end. */
export const LAST_SECONDS = 20;

/** Never under 0: the server ends the call, not the page. */
export function secondsLeft(minutes: number, elapsedSeconds: number): number {
  return Math.max(0, minutes * 60 - elapsedSeconds);
}

/** 1:24 */
export function clockTime(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

/** Whole seconds since then. 0 while there is no beginning. */
export function useElapsedSeconds(since: number | null): number {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (since === null) return;
    // More often than the clock changes, so that it never skips a second.
    const timer = setInterval(
      () => setSeconds(Math.max(0, Math.floor((Date.now() - since) / 1_000))),
      250,
    );
    return () => clearInterval(timer);
  }, [since]);
  return since === null ? 0 : seconds;
}
