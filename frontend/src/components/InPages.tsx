import { useState, type ReactNode } from "react";
import { existingPage, rememberSize, usualSize, type Size } from "../api/paging.ts";
import { Paged } from "./Paged.tsx";

interface InPagesProps<Row> {
  label: string;
  /** All of them: this is for lists that the browser already has in full. */
  rows: readonly Row[];
  /** To start with. Otherwise what was last chosen for any list. */
  size?: Size;
  className?: string;
  children: (shown: readonly Row[]) => ReactNode;
}

/** Shows a list that is already here a page at a time. */
export function InPages<Row>({ label, rows, className, children, ...start }: InPagesProps<Row>) {
  const [{ page: asked, size }, setAt] = useState(() => ({
    page: 1,
    size: start.size ?? usualSize(),
  }));
  const page = existingPage(asked, size, rows.length);
  const shown = rows.slice((page - 1) * size, page * size);
  return (
    <Paged
      label={label}
      className={className}
      pages={{
        page,
        size,
        count: shown.length,
        total: rows.length,
        hasNextPage: page * size < rows.length,
        isTurning: false,
        next: () => setAt({ page: page + 1, size }),
        previous: () => setAt({ page: page - 1, size }),
        setSize: (chosen) => {
          rememberSize(chosen);
          setAt({ page: 1, size: chosen });
        },
      }}
    >
      {children(shown)}
    </Paged>
  );
}
