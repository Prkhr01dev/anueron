import { useEffect, useId, useRef, type ReactNode } from "react";
import { rowsOn, SIZES, sizeFrom } from "../api/paging.ts";
import type { PageControl } from "../api/usePages.ts";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";

const { table } = strings;

interface PagedProps {
  /** Names the list for screen readers. */
  label: string;
  pages: PageControl;
  className?: string | undefined;
  children: ReactNode;
}

/** A list that comes in pages, with the control for them below it. */
export function Paged({ label, pages, className = "", children }: PagedProps) {
  const { page, size, isTurning } = pages;
  const list = useRef<HTMLDivElement>(null);
  const control = useRef<HTMLDivElement>(null);
  const isPressed = useRef(false);

  // Reading goes on at the first new row, once it is there.
  useEffect(() => {
    if (isTurning || !isPressed.current) return;
    isPressed.current = false;
    const at = document.activeElement;
    // Somebody may still be going through the sizes.
    if (at instanceof HTMLSelectElement) return;
    // Safari gives a pressed button no focus, and a larger size can take this control away.
    // Whoever has moved on meanwhile stays there.
    if (at === document.body || control.current?.contains(at)) showTop(list.current);
  }, [page, size, isTurning]);

  function turn(go: () => void): void {
    isPressed.current = true;
    go();
  }

  return (
    <div className={`paged ${className}`} aria-busy={isTurning}>
      <div ref={list} className="paged-rows" role="group" aria-label={label} tabIndex={-1}>
        {children}
      </div>
      <div ref={control} className="pager">
        <Pager label={label} pages={pages} turn={turn} />
      </div>
    </div>
  );
}

function showTop(list: HTMLElement | null): void {
  if (!list) return;
  list.focus({ preventScroll: true });
  // Either the list scrolls by itself or the page does.
  list.scrollTop = 0;
  const { top } = list.getBoundingClientRect();
  if (top < parseFloat(getComputedStyle(list).scrollMarginTop)) {
    list.scrollIntoView({ block: "start" });
  }
}

interface PagerProps extends Pick<PagedProps, "label" | "pages"> {
  turn: (go: () => void) => void;
}

function Pager({ label, pages, turn }: PagerProps) {
  const { page, size, count, total, hasNextPage, isTurning } = pages;
  const sizeId = useId();
  if (page === 1 && !hasNextPage) return null;
  const { first, last } = rowsOn(page, size, count ?? 0);
  const all = total === undefined ? undefined : { pages: Math.ceil(total / size), rows: total };
  return (
    <nav className="table-foot" aria-label={table.pages(label)}>
      <span role="status">{count ? table.page(page, first, last, all) : table.pageOnly(page)}</span>
      <div className="page-size choose">
        <label htmlFor={sizeId}>{table.pageSize}</label>
        <select
          id={sizeId}
          value={size}
          onChange={({ target }) => {
            const chosen = sizeFrom(Number(target.value));
            if (chosen) turn(() => pages.setSize(chosen));
          }}
        >
          {SIZES.map((each) => (
            <option key={each}>{each}</option>
          ))}
        </select>
      </div>
      <div className="page-turns">
        <Button
          aria-label={table.previousPage}
          disabled={page === 1}
          isBusy={isTurning}
          onClick={() => turn(pages.previous)}
        >
          {table.previous}
        </Button>
        <Button
          aria-label={table.nextPage}
          disabled={!hasNextPage}
          isBusy={isTurning}
          onClick={() => turn(pages.next)}
        >
          {table.next}
        </Button>
      </div>
    </nav>
  );
}
