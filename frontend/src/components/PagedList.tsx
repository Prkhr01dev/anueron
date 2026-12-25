import { useInfiniteQuery, type QueryKey } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { EmptyState } from "./EmptyState.tsx";
import { QueryView } from "./QueryView.tsx";

/** What every paged endpoint answers with. */
export interface PageOf<Item> {
  items: Item[];
  next_before: string | null;
}

/** Spread this into the endpoint's `query`. */
export interface Cursor {
  before?: string;
}

interface PagedListProps<Item> {
  /** Names the list for screen readers. */
  label: string;
  empty: string;
  queryKey: QueryKey;
  load: (cursor: Cursor, signal: AbortSignal) => Promise<PageOf<Item>>;
  children: (item: Item) => ReactNode;
}

/** Newest first, with a button for older items. */
export function PagedList<Item extends { id: string }>({
  label,
  empty,
  queryKey,
  load,
  children,
}: PagedListProps<Item>) {
  const query = useInfiniteQuery({
    queryKey,
    queryFn: ({ pageParam, signal }) => load(pageParam ? { before: pageParam } : {}, signal),
    initialPageParam: "",
    getNextPageParam: (page) => page.next_before,
    select: ({ pages }) => pages.flatMap((page) => page.items),
  });
  return (
    <QueryView query={query}>
      {(items) =>
        items.length === 0 ? (
          <EmptyState text={empty} />
        ) : (
          <div className="stack">
            <ul className="list" aria-label={label}>
              {items.map((item) => (
                <li key={item.id}>{children(item)}</li>
              ))}
            </ul>
            {query.hasNextPage && (
              <Button isBusy={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>
                {strings.common.showMore}
              </Button>
            )}
          </div>
        )
      }
    </QueryView>
  );
}
