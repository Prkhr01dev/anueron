import { useEffect, useState, type ReactNode } from "react";
import { existingPage, sizeFrom, rememberSize, usualSize, type Size } from "../api/paging.ts";
import { keepHere, keptHere } from "../app/router.tsx";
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

interface At {
  page: number;
  size: Size;
}

/** Shows a list that is already here a page at a time. */
export function InPages<Row>({ label, rows, className, children, ...start }: InPagesProps<Row>) {
  const name = `rows of ${label}`;
  const [{ page: asked, size }, setAt] = useState<At>(
    () => keptAt(keptHere(name)) ?? { page: 1, size: start.size ?? usualSize() },
  );
  const page = existingPage(asked, size, rows.length);
  // As in `usePages`: a reload, or the way back to here, shows the same page.
  useEffect(() => {
    keepHere(name, { page, size });
  });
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

function keptAt(value: unknown): At | null {
  if (typeof value !== "object" || value === null) return null;
  const { page, size } = value as Partial<At>;
  const known = sizeFrom(size ?? 0);
  return known && Number.isInteger(page) && Number(page) > 0
    ? { page: Number(page), size: known }
    : null;
}
