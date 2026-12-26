import { keepPreviousData, useInfiniteQuery, type QueryKey } from "@tanstack/react-query";

/** What every paged endpoint answers with. */
export interface PageOf<Row> {
  items: Row[];
  next_before: string | null;
}

/** Spread this into the endpoint's `query`. */
export interface Cursor {
  before?: string;
}

interface PagesOptions<Row> {
  /** Includes every filter: a filter covers all rows, so the server applies it. */
  queryKey: QueryKey;
  load: (cursor: Cursor, signal: AbortSignal) => Promise<PageOf<Row>>;
  /** In milliseconds, for rows that change by themselves. */
  refetchInterval?: number | false;
}

/** Newest first, as one list. The old rows stay while a changed filter loads. */
export function usePages<Row>({ queryKey, load, refetchInterval = false }: PagesOptions<Row>) {
  return useInfiniteQuery({
    queryKey,
    queryFn: ({ pageParam, signal }) => load(pageParam ? { before: pageParam } : {}, signal),
    initialPageParam: "",
    getNextPageParam: (page) => page.next_before,
    select: ({ pages }) => pages.flatMap((page) => page.items),
    placeholderData: keepPreviousData,
    refetchInterval,
  });
}

export type Pages<Row> = ReturnType<typeof usePages<Row>>;
