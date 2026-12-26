import { useEffect, useState } from "react";

const TYPING_PAUSE_MS = 400;

/** The text once nobody has typed for a moment, so each letter is not a request. */
export function useSettled(text: string): string {
  const [settled, setSettled] = useState(text);
  useEffect(() => {
    const pause = setTimeout(() => setSettled(text), TYPING_PAUSE_MS);
    return () => clearTimeout(pause);
  }, [text]);
  return settled;
}
