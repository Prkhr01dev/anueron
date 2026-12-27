import { hashKey, keepPreviousData, useQuery, type QueryKey } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { forgetHere, keepHere, keptHere } from "../app/router.tsx";
import {
  firstPage,
  keptPlace,
  pageAfter,
  pageBefore,
  pageNumber,
  placeIn,
  placeWith,
  rememberSize,
  requestFor,
  usualSize,
  type Place,
  type Size,
} from "./paging.ts";

/** What every paged endpoint answers with. */
export interface PageOf<Row> {
  items: Row[];
  next_before: string | null;
  /** In the whole list, where the server counts it. */
  total?: number;
}

/** Spread this into the endpoint's `query`. */
export interface Cursor {
  before?: string;
  limit: number;
}

/** What the control below a list needs. */
export interface PageControl {
  /** Of the rows on the screen. */
  page: number;
  size: Size;
  /** Rows on the screen, or undefined when there are none to show yet. */
  count: number | undefined;
  /** Only where it is known. */
  total?: number;
  hasNextPage: boolean;
  /** Another page is on its way, and the old rows are still there. */
  isTurning: boolean;
  next: () => void;
  previous: () => void;
  setSize: (size: Size) => void;
}

interface PagesOptions<Row> {
  /** Includes every filter: a filter covers all rows, so the server applies it. */
  queryKey: QueryKey;
  /** Loads the same page again when it changes. A changed `queryKey` starts at page 1. */
  revision?: string;
  load: (cursor: Cursor, signal: AbortSignal) => Promise<PageOf<Row>>;
  /** In milliseconds, for rows that change by themselves. */
  refetchInterval?: number | false;
}

export interface Pages<Row> extends PageControl {
  data: Row[] | undefined;
  error: Error | null;
  isFetching: boolean;
  isPlaceholderData: boolean;
  refetch: () => unknown;
  /** Another one for each page of each list, from the moment it is asked for. */
  place: string;
}

/** In the server's order, a page at a time. The old rows stay while another page or filter loads. */
export function usePages<Row>(options: PagesOptions<Row>): Pages<Row> {
  const { queryKey, revision, load, refetchInterval = false } = options;
  const list = hashKey(queryKey);
  const [at, setAt] = useState(() => ({
    list,
    place: keptPlace(keptHere(list)) ?? firstPage(usualSize()),
  }));
  const place = placeIn(list, at);
  const go = (next: Place) => setAt({ list, place: next });
  if (at.list !== list) go(place);
  useKept(list, place);

  const page = pageNumber(place);
  const query = useQuery({
    queryKey: [...queryKey, { ...requestFor(place), page, revision }],
    queryFn: async ({ signal }) => ({
      ...(await load(requestFor(place), signal)),
      page,
      size: place.size,
    }),
    placeholderData: keepPreviousData,
    refetchInterval,
  });
  const { data, isPlaceholderData, isFetching } = query;
  if (data && !isPlaceholderData && !isFetching) {
    const next = placeWith(place, data.items.length);
    if (next !== place) go(next);
  }

  return {
    data: data?.items,
    error: query.error,
    isFetching,
    isPlaceholderData,
    refetch: query.refetch,
    place: hashKey([list, place]),
    page: data?.page ?? page,
    size: place.size,
    count: data?.items.length,
    ...(data?.total !== undefined && { total: data.total }),
    hasNextPage: Boolean(data?.next_before),
    isTurning: isPlaceholderData,
    next: () => {
      // The old rows' cursor would lead to the page that is already loading.
      if (data?.next_before && !isPlaceholderData) go(pageAfter(place, data.next_before));
    },
    previous: () => {
      if (!isPlaceholderData) go(pageBefore(place));
    },
    setSize: (size) => {
      rememberSize(size);
      go(firstPage(size));
    },
  };
}

/** Back from a call or an order leads to the page it was opened from. */
function useKept(list: string, place: Place): void {
  const last = useRef(list);
  // After every drawing, because a new address starts without anything kept.
  useEffect(() => {
    if (last.current !== list) forgetHere(last.current);
    last.current = list;
    keepHere(list, place);
  });
}
