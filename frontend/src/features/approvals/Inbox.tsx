import type { Schemas } from "../../api/client.ts";
import type { Pages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { formatShortDay, formatTime, todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { canSelect } from "./bulk.ts";
import { byDay, dayName, timeOf } from "./days.ts";
import { ProposalStatusTag } from "./ProposalStatusTag.tsx";
import { summaryOf } from "./summary.ts";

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
  selected: ReadonlySet<string>;
  /** With Shift it takes every row from the last one that was picked. */
  onPick: (id: string, isRange: boolean) => void;
}

export function Inbox({ rows, query, shownId, search, selected, onPick }: InboxProps) {
  const today = todayInIndia();
  const days = byDay(rows);
  return (
    <div className="list-scroll">
      {days.map(({ day, rows: ofDay }, index) => (
        <section key={`${day} ${String(index)}`}>
          <h3 className="day-label">
            <span>{dayName(day, today)}</span>
            {/* Only the last day can go on in rows that are not loaded yet. */}
            {(index < days.length - 1 || !query.hasNextPage) && <span>{ofDay.length}</span>}
          </h3>
          <ul>
            {ofDay.map((row) => (
              <Row
                key={row.id}
                row={row}
                isToday={day === today}
                isShown={row.id === shownId}
                isSelected={selected.has(row.id)}
                search={search}
                onPick={onPick}
              />
            ))}
          </ul>
        </section>
      ))}
      {query.hasNextPage && (
        <div className="list-more">
          <Button isBusy={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>
            {common.showMore}
          </Button>
        </div>
      )}
    </div>
  );
}

interface RowProps extends Pick<InboxProps, "search" | "onPick"> {
  row: Proposal;
  isToday: boolean;
  isShown: boolean;
  isSelected: boolean;
}

function Row({ row, isToday, isShown, isSelected, search, onPick }: RowProps) {
  const { role } = useUser();
  const { id, status } = row;
  const name = nameOf(row);
  const summary = summaryOf(row);
  const time = timeOf(row);
  return (
    <li className={isShown ? "request shown" : "request"} data-picked={isSelected || undefined}>
      {canSelect(role, row) && (
        <label className="request-check">
          <input
            type="checkbox"
            aria-label={table.select(`${name}, ${summary}`)}
            checked={isSelected}
            onChange={({ nativeEvent }) =>
              onPick(id, nativeEvent instanceof MouseEvent && nativeEvent.shiftKey)
            }
          />
        </label>
      )}
      <Link
        id={rowId(id)}
        href={href("/approvals/:id", { id }) + search}
        aria-current={isShown || undefined}
      >
        <strong className="cut">
          <PlainText text={name} />
        </strong>
        <span className="faint when">
          {isToday ? formatTime(time) : formatShortDay(todayInIndia(new Date(time)))}
        </span>
        <span className="muted cut">
          <PlainText text={summary} />
        </span>
        <ProposalStatusTag status={status} />
      </Link>
    </li>
  );
}
