import type { Schemas } from "../../api/client.ts";
import type { Pages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import type { Selection } from "../../components/DataTable.tsx";
import { RowMenu } from "../../components/RowMenu.tsx";
import { formatDayTime, humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { canSelect } from "./bulk.ts";
import { ProposalStatusTag } from "./ProposalStatusTag.tsx";

const { approvals, common, table } = strings;

type Proposal = Schemas["ProposalSummary"];

/** The element that takes the focus again when a phone goes back from this request. */
export function rowId(id: string): string {
  return `request-${id}`;
}

export function nameOf({ contact_name }: Pick<Proposal, "contact_name">): string {
  return contact_name ?? approvals.unknownContact;
}

interface InboxProps {
  rows: readonly Proposal[];
  query: Pick<Pages<Proposal>, "hasNextPage" | "isFetchingNextPage" | "fetchNextPage">;
  shownId: string | undefined;
  /** The filters, so that opening a request keeps them. */
  search: string;
  selection: Selection;
}

export function Inbox({ rows, query, shownId, search, selection }: InboxProps) {
  const { ids: selected, onChange: onSelect, isPicking } = selection;
  const { role } = useUser();
  const selectable = rows.filter((row) => canSelect(role, row)).map(({ id }) => id);
  const isAll = selectable.length > 0 && selectable.every((id) => selected.has(id));

  function toggle(id: string): void {
    const next = new Set(selected);
    if (!next.delete(id)) next.add(id);
    onSelect(next);
  }

  return (
    <div className={isPicking ? "panel inbox picking" : "panel inbox"}>
      <div className="inbox-head">
        {selectable.length > 0 && (
          <label className="inbox-check">
            <input
              type="checkbox"
              checked={isAll}
              ref={(input) => {
                if (input) input.indeterminate = selected.size > 0 && !isAll;
              }}
              onChange={() => onSelect(new Set(isAll ? [] : selectable))}
            />
            <span className="visually-hidden">{approvals.selectAll}</span>
          </label>
        )}
        <span>{table.count(rows.length, query.hasNextPage)}</span>
      </div>
      <ul aria-label={approvals.title}>
        {rows.map((row) => (
          <li key={row.id} className={row.id === shownId ? "current" : undefined}>
            {canSelect(role, row) && (
              <label className="inbox-check">
                <input
                  type="checkbox"
                  checked={selected.has(row.id)}
                  onChange={() => toggle(row.id)}
                />
                <span className="visually-hidden">
                  {table.select(`${nameOf(row)}, ${row.summary ?? humanise(row.action)}`)}
                </span>
              </label>
            )}
            <Link
              id={rowId(row.id)}
              className="inbox-link"
              href={href("/approvals/:id", { id: row.id }) + search}
              aria-current={row.id === shownId || undefined}
            >
              <span>
                <strong>{nameOf(row)}</strong>{" "}
                <span className="muted small">
                  {formatDayTime(row.call_started_at ?? row.created_at)}
                </span>
              </span>
              <span className="muted">{row.summary ?? humanise(row.action)}</span>
              <ProposalStatusTag status={row.status} />
            </Link>
            <RowMenu
              name={nameOf(row)}
              items={[
                {
                  label: approvals.review,
                  icon: "eye",
                  href: href("/approvals/:id", { id: row.id }) + search,
                },
                {
                  label: approvals.openCall,
                  icon: "calls",
                  href: href("/calls/:id", { id: row.call_id }),
                },
              ]}
            />
          </li>
        ))}
      </ul>
      {query.hasNextPage && (
        <div className="inbox-foot">
          <Button isBusy={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>
            {common.showMore}
          </Button>
        </div>
      )}
    </div>
  );
}
