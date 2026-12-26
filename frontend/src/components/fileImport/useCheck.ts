import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import type { Kind } from "./plan.ts";

const TYPING_PAUSE_MS = 300;

export function sendRows(
  kind: Kind,
  rows: Schemas["GivenRow"][],
  options: { dry_run: boolean; signal?: AbortSignal },
): Promise<Schemas["ImportReport"]> {
  const { dry_run, signal } = options;
  const input = { query: { dry_run }, body: { rows }, savesNothing: dry_run };
  return api("post", `/api/v1/${kind}/import/rows`, signal ? { ...input, signal } : input);
}

/** Asks the import itself what it would refuse, again after every change. Saves nothing. */
export function useCheck(kind: Kind, rows: Schemas["GivenRow"][]) {
  const now = JSON.stringify(rows);
  const [settled, setSettled] = useState(now);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(now), TYPING_PAUSE_MS);
    return () => clearTimeout(timer);
  }, [now]);
  const query = useQuery({
    queryKey: ["file-check", kind, now],
    queryFn: ({ signal }) => sendRows(kind, rows, { dry_run: true, signal }),
    enabled: settled === now && rows.length > 0,
    placeholderData: keepPreviousData,
    // Rows hold names and numbers, so they do not stay in memory.
    gcTime: 0,
    staleTime: Infinity,
  });
  return {
    ...query,
    /** The answer is about exactly these rows. */
    isCurrent: query.isSuccess && !query.isPlaceholderData && !query.isFetching,
  };
}
