import type { UseQueryResult } from "@tanstack/react-query";
import { useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { spotAfter } from "../../components/charts/scale.ts";
import { lengthOf } from "../../components/period.ts";
import { formatDuration, WEEKDAYS } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { Part, Question } from "./Block.tsx";
import { busiestHours, hourGridOf, shadeOf } from "./figures.ts";
import { listOf, type Scope } from "./queries.ts";

type Figures = Schemas["CallFigures"];
type Cell = Schemas["HourCalls"];

const { when } = strings.dashboard;
/** More equal hours than this are no pattern. */
const MOST_BUSIEST = 2;

interface WhenTheyCallProps {
  query: UseQueryResult<Figures>;
  scope: Scope;
}

/** Section 3. */
export function WhenTheyCall({ query, scope }: WhenTheyCallProps) {
  return (
    <Question title={when.title}>
      <Part name={when.title} query={query} lines={6}>
        {({ incoming, previous, talk }) => {
          const before = previous.path.calls > 0 ? previous.talk : null;
          const length = <Talk talk={talk} before={before} scope={scope} />;
          if (scope.direction === "outbound" || incoming.calls === 0) {
            return (
              <>
                <p className="muted">{when.onlyOutgoing}</p>
                {length}
              </>
            );
          }
          if (incoming.hours.length === 0) {
            return (
              <>
                <p className="muted">{when.tooFew(incoming.calls)}</p>
                {length}
              </>
            );
          }
          return (
            <div className="dash-pair">
              <Hours cells={incoming.hours} busiest={incoming.busiest} scope={scope} />
              <div>
                <Busiest incoming={incoming} scope={scope} />
                {length}
              </div>
            </div>
          );
        }}
      </Part>
    </Question>
  );
}

function Busiest({ incoming, scope }: { incoming: Figures["incoming"]; scope: Scope }) {
  const { hours, calls } = busiestHours(incoming.hours);
  const [single] = incoming.busiest;
  const stands = hours.length <= MOST_BUSIEST;
  return (
    <>
      <p className="dash-figure">{stands ? when.busiest(hours) : when.noBusiest}</p>
      <p className="muted">
        {stands && `${when.share(calls, hours.length)} `}
        <Link className="text-link" href={listOf("/calls", scope, { direction: "inbound" })}>
          {when.incoming(incoming.calls)}
        </Link>
        .{" "}
        {single &&
          incoming.busiest.length <= MOST_BUSIEST &&
          when.single(
            incoming.busiest.map(({ weekday, hour }) => when.at(dayName(weekday).long, hour)),
            single.calls,
          )}
      </p>
    </>
  );
}

interface TalkProps {
  talk: Schemas["Talk"];
  /** Null when there were no calls before. */
  before: Schemas["Talk"] | null;
  scope: Scope;
}

function Talk({ talk, before, scope }: TalkProps) {
  if (talk.calls === 0) return <p className="muted small">{when.noRecording}</p>;
  return (
    <>
      <dl className="dash-duo">
        <div>
          <dt>{when.conversation}</dt>
          <dd className="dash-figure">
            <Link href={listOf("/calls", scope, { recorded: "yes" })}>
              {when.minutes(talk.minutes)}
            </Link>
          </dd>
        </div>
        <div>
          <dt>{when.usual}</dt>
          {talk.median_seconds === null ? (
            <dd className="muted small">{when.fewLengths}</dd>
          ) : (
            <dd className="dash-figure">{formatDuration(talk.median_seconds * 1000)}</dd>
          )}
        </div>
      </dl>
      <p className="faint small">
        {when.note(talk.calls)} {before && when.noteBefore(before.minutes, lengthOf(scope.days))}
      </p>
    </>
  );
}

/** The API counts from Monday, and the list of names from Sunday. */
function dayName(weekday: number): { short: string; long: string } {
  return WEEKDAYS[weekday % 7] ?? { short: "", long: "" };
}

const idOf = ({ weekday, hour }: Pick<Cell, "weekday" | "hour">) => `${weekday}-${hour}`;

interface HoursProps {
  cells: readonly Cell[];
  busiest: readonly Cell[];
  scope: Scope;
}

/** A table for everybody. One stop for the Tab key, and arrow keys between the filled cells. */
function Hours({ cells, busiest, scope }: HoursProps) {
  const { hours, rows, most } = hourGridOf(cells);
  const table = useRef<HTMLTableElement>(null);
  const middle = hours.indexOf(busiestHours(cells).hours[0] ?? -1);
  const start = useRef(middle);
  useLayoutEffect(() => {
    // Where the grid is wider than its place, the busiest hour is what one sees first.
    const head = table.current?.tHead?.rows[0]?.cells[start.current + 1];
    const view = table.current?.parentElement;
    if (!head || !view) return;
    view.scrollLeft = head.offsetLeft + (head.offsetWidth - view.clientWidth) / 2;
  }, []);
  const [stop, setStop] = useState<string | null>(null);
  const [first] = cells;
  const current = cells.some((cell) => idOf(cell) === stop) ? stop : first && idOf(first);
  const top = new Set(busiest.length <= MOST_BUSIEST ? busiest.map(idOf) : []);

  function onKeyDown(event: KeyboardEvent): void {
    const spots = cells.map((cell) => ({ row: cell.weekday, at: cell.hour, id: idOf(cell) }));
    const from = spots.find(({ id }) => id === current);
    const to = from && spotAfter(spots, from, event.key);
    if (!to) return;
    event.preventDefault();
    setStop(to.id);
    table.current?.querySelector<HTMLElement>(`[data-cell="${to.id}"]`)?.focus();
  }

  return (
    <div className="hours-scroll">
      <table ref={table} className="hours" onKeyDown={onKeyDown}>
        <caption className="visually-hidden">{when.gridLabel}</caption>
        <thead>
          <tr>
            <th scope="col">
              <span className="visually-hidden">{when.day}</span>
            </th>
            {hours.map((hour, index) => (
              <th key={hour} scope="col">
                {/* Every second one has room to be written out. */}
                <span className={index % 2 ? "visually-hidden" : undefined}>{when.hour(hour)}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ weekday, calls }) => (
            <tr key={weekday}>
              <th scope="row">
                <abbr title={dayName(weekday).long}>{dayName(weekday).short}</abbr>
              </th>
              {hours.map((hour, index) => {
                const count = calls[index] ?? 0;
                const cell = { weekday, hour };
                const id = idOf(cell);
                return (
                  <td
                    key={hour}
                    className={`shade-${shadeOf(count, most)}${top.has(id) ? " busiest" : ""}`}
                  >
                    {count > 0 && (
                      <Link
                        href={listOf("/calls", scope, { ...cell, direction: "inbound" })}
                        data-cell={id}
                        tabIndex={id === current ? 0 : -1}
                        title={when.cell(dayName(weekday).long, hour, count)}
                        aria-label={when.cell(dayName(weekday).long, hour, count)}
                        onFocus={() => setStop(id)}
                      >
                        {count}
                      </Link>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
