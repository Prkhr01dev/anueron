import type { Pages } from "../api/usePages.ts";
import { moveFocus } from "../app/announce.ts";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import type { EmptyStateProps } from "./EmptyState.tsx";

/** At most so many rows and no more pages, without a filter. Then there is nothing to search. */
export function hasAtMost<Row>(rows: number, query: Pages<Row>, isFiltered: boolean): boolean {
  const { data, page, hasNextPage, isPlaceholderData } = query;
  if (isFiltered || isPlaceholderData || !data) return false;
  return page === 1 && !hasNextPage && data.length <= rows;
}

/** What a list says when its filters leave nothing. Clearing them moves the focus to the list. */
export function noMatch(title: string, listId: string, clear: () => void): EmptyStateProps {
  return {
    icon: "search",
    title,
    text: strings.common.noMatchHint,
    children: (
      <Button
        onClick={() => {
          clear();
          moveFocus(listId);
        }}
      >
        {strings.common.removeFilters}
      </Button>
    ),
  };
}

/** Takes every one that is in use out of the list. */
export function clearAll(
  filters: readonly { value: string; onChange: (value: string) => void }[],
): void {
  for (const { value, onChange } of filters) if (value) onChange("");
}
