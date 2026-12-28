import type { Schemas } from "../../api/client.ts";
import type { Pages } from "../../api/usePages.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { PlainText } from "../../components/PlainText.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { formatShortDay, formatTime, todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { canSelect } from "./bulk.ts";
import { byDay, dayName, timeOf } from "./days.ts";
import { ProposalStatusTag } from "./ProposalStatusTag.tsx";
import { summaryOf } from "./summary.ts";

const { table } = strings;
type Proposal = Schemas["ProposalSummary"];

/** The element that takes the focus again when a phone goes back from this request. */
export function rowId(id: string): string {
  return `request-${id}`;
}

export function nameOf({ contact_name }: Pick<Proposal, "contact_name">): string {
  return contact_name;
}

interface InboxProps {
  rows: readonly Proposal[];
  pages: Pick<Pages<Proposal>, "page" | "hasNextPage">;
  shownId: string | undefined;
  /** The filters, so that opening a request keeps them. */
  search: string;
  selected: ReadonlySet<string>;
  /** With Shift it takes every row from the last one that was picked. */
  onPick: (id: string, isRange: boolean) => void;
}

export function Inbox({ rows, pages, shownId, search, selected, onPick }: InboxProps) {
  const today = todayInIndia();
  const days = byDay(rows);
  return (
    <>
      {days.map(({ day, rows: ofDay }, index) => (
        <section key={`${day} ${String(index)}`}>
          <h3 className="day-label">
            <span>{dayName(day, today)}</span>
            {/* The first and the last day can go on on the pages before and after. */}
            {(index > 0 || pages.page === 1) && (index < days.length - 1 || !pages.hasNextPage) && (
              <span>{ofDay.length}</span>
            )}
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
    </>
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
        <Avatar name={name} size="row" />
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
