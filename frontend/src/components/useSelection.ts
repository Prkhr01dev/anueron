import { useState } from "react";
import type { Pages } from "../api/usePages.ts";

const NONE: ReadonlySet<string> = new Set();

/**
 * The rows picked on one page of a list. Only rows on the screen count, so nobody acts on hidden
 * ones, and another page, page size or filter starts without any.
 */
export function useSelection<Row extends { id: string }>(
  rows: readonly Row[] = [],
  { place, page, hasNextPage }: Pick<Pages<Row>, "place" | "page" | "hasNextPage">,
) {
  const [picked, setPicked] = useState({ place, ids: NONE });
  const [isPicking, setIsPicking] = useState(false);
  // Forgotten for good: coming back to a page must not bring back what was picked there.
  if (picked.place !== place) setPicked({ place, ids: NONE });
  const chosen = picked.place === place ? rows.filter(({ id }) => picked.ids.has(id)) : [];
  const setIds = (ids: ReadonlySet<string>) => setPicked({ place, ids });
  const clear = () => setIds(NONE);
  return {
    chosen,
    clear,
    /** For BulkBar. */
    hasOtherPages: page > 1 || hasNextPage,
    /** For DataTable's `selection`. */
    table: { ids: new Set(chosen.map(({ id }) => id)), onChange: setIds, isPicking },
    /** For PickButton. */
    picking: {
      isPicking,
      onToggle: () => {
        setIsPicking(!isPicking);
        clear();
      },
    },
  };
}
