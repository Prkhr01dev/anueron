import { useQuery } from "@tanstack/react-query";
import { useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { CallDots, type CallDot } from "../../components/charts/CallDots.tsx";
import type { Look } from "../../components/charts/parts.ts";
import { spotAfter } from "../../components/charts/scale.ts";
import { Section } from "../../components/Section.tsx";
import { formatDuration, formatTime, WEEKDAYS } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { timeOf } from "../calls/callState.ts";
import { Nothing, Panel, PanelBones } from "./Block.tsx";
import { busiestHours, hourGridOf, shadeOf } from "./figures.ts";
import { callsQuery, listOf, type Scope } from "./queries.ts";

type Figures = Schemas["CallFigures"];
type Cell = Schemas["HourCalls"];

const { when } = strings.dashboard;
/** More equal hours than this are no pattern. */
const MOST_BUSIEST = 2;

interface WhenTheyCallProps {
  figures: Figures;
  scope: Scope;
}

/** Each call at its time while there are few, and a grid of the hours once there is a pattern. */
export function WhenTheyCall({ figures: { incoming }, scope }: WhenTheyCallProps) {
  if (scope.direction === "outbound" || incoming.calls === 0) {
    return (
      <Section title={when.title} isFlush>
        <Nothing>{when.onlyOutgoing}</Nothing>
      </Section>
    );
  }
  if (incoming.hours.length === 0) return <EachCall count={incoming.calls} scope={scope} />;
  return (
    <Section
      title={when.title}
      note={when.zone}
      foot={
        <Link className="text-link" href={listOf("/calls", scope, { direction: "inbound" })}>
          {when.incoming(incoming.calls)}
        </Link>
      }
    >
      <Busiest incoming={incoming} />
      <Hours cells={incoming.hours} busiest={incoming.busiest} scope={scope} />
    </Section>
  );
}

const LOOKS: Partial<Record<Schemas["CallState"], Look>> = {
  completed: "completed",
  ended_early: "ended_early",
  not_reached: "not_reached",
  dial_unknown: "unclear",
  cancelled: "cancelled",
};

function dotOf(call: Schemas["CallSummary"]): CallDot {
  const { id, contact_name, state, recording_ms } = call;
  const at = timeOf(call);
  const words = [
    contact_name,
    formatTime(at),
    recording_ms && formatDuration(recording_ms),
    state !== "completed" && strings.calls.states[state],
  ];
  return { id, at, look: LOOKS[state] ?? "processing", label: words.filter(Boolean).join(", ") };
}

function EachCall({ count, scope }: { count: number; scope: Scope }) {
  const incoming: Scope = { ...scope, direction: "inbound" };
  const query = useQuery(callsQuery(incoming));
  return (
    <Panel
      title={when.title}
      note={when.zone}
      foot={
        <>
          <span className="mouse-only">{when.each(count)}</span>
          <span className="touch-only">{when.eachDay(count)}</span>
        </>
      }
      query={query}
      loading={<PanelBones lines={3} />}
    >
      {({ items }) => (
        <div className="card-body">
          <CallDots
            label={when.title}
            calls={items.map(dotOf)}
            hrefFor={(id) => href("/calls/:id", { id })}
            hrefForDay={(day) =>
              listOf(
                "/calls",
                { ...incoming, days: { first: day, last: day } },
                { outcome: "attempted" },
              )
            }
          />
        </div>
      )}
    </Panel>
  );
}

/** In words what the grid shows. */
function Busiest({ incoming }: { incoming: Figures["incoming"] }) {
  const { hours, calls } = busiestHours(incoming.hours);
  const [single] = incoming.busiest;
  const stands = hours.length <= MOST_BUSIEST;
  return (
    <p className="busiest-words">
      <strong>{stands ? when.busiest(hours) : when.noBusiest}</strong>{" "}
      <span className="muted">
        {stands && `${when.share(calls, hours.length)} ${when.incoming(incoming.calls)}. `}
        {single &&
          incoming.busiest.length <= MOST_BUSIEST &&
          when.single(
            incoming.busiest.map(({ weekday, hour }) => when.at(dayName(weekday).long, hour)),
            single.calls,
          )}
      </span>
    </p>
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
