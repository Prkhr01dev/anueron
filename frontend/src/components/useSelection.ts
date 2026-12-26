import { useState } from "react";

/** The rows picked in a DataTable. Only rows on the screen count, so nobody acts on hidden ones. */
export function useSelection<Row extends { id: string }>(rows: readonly Row[] = []) {
  const [ids, setIds] = useState<ReadonlySet<string>>(new Set());
  const [isPicking, setIsPicking] = useState(false);
  const chosen = rows.filter(({ id }) => ids.has(id));
  const clear = () => setIds(new Set());
  return {
    chosen,
    clear,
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
