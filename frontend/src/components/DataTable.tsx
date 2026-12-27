import type { ReactNode } from "react";
import type { Pages } from "../api/usePages.ts";
import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";
import { EmptyState, type EmptyStateProps } from "./EmptyState.tsx";
import { Paged } from "./Paged.tsx";
import { QueryView } from "./QueryView.tsx";
import { RowMenu, type MenuItem } from "./RowMenu.tsx";

export interface Column<Row> {
  key: string;
  header: string;
  cell: (row: Row) => ReactNode;
  /** Where it goes in the stacked row on a phone. Left out there when absent. "start" and "end" share a line. */
  phone?: "title" | "status" | "detail" | "start" | "end";
  /** The whole column is left out while no row has anything in it. */
  hasValue?: (row: Row) => boolean;
  isNumber?: boolean;
}

export interface Selection {
  ids: ReadonlySet<string>;
  onChange: (ids: ReadonlySet<string>) => void;
  /** Phones show the checkboxes only while this is true. */
  isPicking: boolean;
}

interface DataTableProps<Row> {
  label: string;
  /** Exactly one has `phone: "title"`: it names the row and opens it. */
  columns: readonly Column<Row>[];
  query: Pages<Row>;
  empty: EmptyStateProps;
  /** Names a row for its menu and checkbox. */
  rowName: (row: Row) => string;
  /** The page a row opens. Null for a row that has none. */
  rowHref?: (row: Row) => string | null;
  /** For a row that opens a drawer instead of a page. */
  onOpen?: (row: Row) => void;
  menu?: (row: Row) => readonly MenuItem[];
  selection?: Selection;
  /** A heading over each run of neighbours that share it, such as their day. */
  groupOf?: (row: Row) => string;
  /** Puts the rows of a page in another order than the server's. */
  compare?: (one: Row, other: Row) => number;
}

/** A table on wide screens and stacked rows on phones. Rows come in pages, newest first. */
export function DataTable<Row extends { id: string }>({
  query,
  empty,
  compare,
  ...table
}: DataTableProps<Row>) {
  const hasRows = query.data !== undefined && query.data.length > 0;
  return (
    <Paged label={table.label} pages={query} className={hasRows ? "panel" : undefined}>
      <QueryView query={query}>
        {(rows) =>
          rows.length === 0 ? (
            <EmptyState {...empty} />
          ) : (
            <Table rows={compare ? rows.toSorted(compare) : rows} {...table} />
          )
        }
      </QueryView>
    </Paged>
  );
}

type TableProps<Row> = Omit<DataTableProps<Row>, "query" | "empty" | "compare"> & {
  rows: readonly Row[];
};

// The roles repeat what the elements mean: browsers drop it once a phone lays rows out as a grid.
function Table<Row extends { id: string }>({ rows, ...table }: TableProps<Row>) {
  const { label, rowName, menu, selection, groupOf } = table;
  const columns = table.columns.filter(({ hasValue }) => !hasValue || rows.some(hasValue));
  const width = columns.length + (selection ? 1 : 0) + (menu ? 1 : 0);
  return (
    <div className="table-scroll">
      <table
        className={selection?.isPicking ? "table picking" : "table"}
        role="table"
        aria-label={label}
      >
        <thead role="rowgroup">
          <tr role="row">
            {selection && (
              <th className="cell-check" role="columnheader">
                <SelectAll rows={rows} {...selection} />
              </th>
            )}
            {columns.map(({ key, header, isNumber }) => (
              <th key={key} role="columnheader" className={isNumber ? "number" : undefined}>
                {header}
              </th>
            ))}
            {menu && (
              <th className="cell-menu" role="columnheader">
                <span className="visually-hidden">{strings.table.actions}</span>
              </th>
            )}
          </tr>
        </thead>
        {groups(rows, groupOf).map((group, index) => (
          <tbody key={`${group.title} ${String(index)}`} role="rowgroup">
            {groupOf && (
              <tr className="group-row" role="row">
                <th colSpan={width} scope="rowgroup" role="rowheader">
                  {group.title}
                </th>
              </tr>
            )}
            {group.rows.map((row) => (
              <tr
                key={row.id}
                id={row.id}
                tabIndex={-1}
                role="row"
                className={selection?.ids.has(row.id) ? "selected" : undefined}
              >
                {selection && (
                  <td className="cell-check" role="cell">
                    <SelectRow id={row.id} name={rowName(row)} {...selection} />
                  </td>
                )}
                {columns.map((column) => (
                  <td
                    key={column.key}
                    role="cell"
                    className={`phone-${column.phone ?? "hidden"} ${column.isNumber ? "number" : ""}`}
                  >
                    {column.phone === "title" ? (
                      <RowTitle row={row} {...table}>
                        {column.cell(row)}
                      </RowTitle>
                    ) : (
                      column.cell(row)
                    )}
                  </td>
                ))}
                {menu && (
                  <td className="cell-menu" role="cell">
                    <RowMenu name={rowName(row)} items={menu(row)} />
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        ))}
      </table>
    </div>
  );
}

/** Neighbours with the same heading, in the order they came in. */
function groups<Row>(rows: readonly Row[], groupOf: ((row: Row) => string) | undefined) {
  const all: { title: string; rows: Row[] }[] = [];
  for (const row of rows) {
    const title = groupOf?.(row) ?? "";
    const last = all.at(-1);
    if (last?.title === title) last.rows.push(row);
    else all.push({ title, rows: [row] });
  }
  return all;
}

type RowTitleProps<Row> = Pick<DataTableProps<Row>, "rowHref" | "onOpen"> & {
  row: Row;
  children: ReactNode;
};

/** Its link or button reaches over the whole row, so a click anywhere opens the row. */
function RowTitle<Row>({ row, rowHref, onOpen, children }: RowTitleProps<Row>) {
  const to = rowHref?.(row);
  if (to) {
    return (
      <Link className="row-title opens" href={to}>
        {children}
      </Link>
    );
  }
  if (onOpen) {
    return (
      <button type="button" className="row-title opens" onClick={() => onOpen(row)}>
        {children}
      </button>
    );
  }
  return <span className="row-title">{children}</span>;
}

/** Only the rows on the screen: nobody should act on rows they have not seen. */
function SelectAll({ rows, ids, onChange }: Selection & { rows: readonly { id: string }[] }) {
  const isAll = rows.every(({ id }) => ids.has(id));
  return (
    <label>
      <input
        type="checkbox"
        checked={isAll}
        ref={(input) => {
          if (input) input.indeterminate = ids.size > 0 && !isAll;
        }}
        onChange={() => onChange(new Set(isAll ? [] : rows.map(({ id }) => id)))}
      />
      <span className="visually-hidden">{strings.table.selectAll}</span>
    </label>
  );
}

function SelectRow({ id, name, ids, onChange }: Selection & { id: string; name: string }) {
  return (
    <label>
      <input
        type="checkbox"
        checked={ids.has(id)}
        onChange={() => {
          const next = new Set(ids);
          if (!next.delete(id)) next.add(id);
          onChange(next);
        }}
      />
      <span className="visually-hidden">{strings.table.select(name)}</span>
    </label>
  );
}
