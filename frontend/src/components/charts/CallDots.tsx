import { useId, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "../../app/router.tsx";
import { clock, WEEKDAYS } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { dayName } from "../period.ts";
import { dayRowsOf, hourAt, hoursOf, placesIn, type DayRow } from "./dots.ts";
import type { Look } from "./parts.ts";
import { spotAfter } from "./scale.ts";
import { useWidth } from "./useWidth.ts";

const { dots } = strings;

export interface CallDot {
  id: string;
  at: string;
  look: Look;
  /** Who it was, when and how long. Its colour in words too, unless it is the usual one. */
  label: string;
}

interface CallDotsProps {
  label: string;
  calls: readonly CallDot[];
  hrefFor: (id: string) => string;
  hrefForDay: (day: string) => string;
}

const ROW = { height: 32, step: 40 };
/** Where the hours start, after the name of the day. */
const LEFT = 62;
const RADIUS = 6.5;
const EDGE = 10;
const EVERY_HOURS = 3;
/** An hour in words is about this wide. */
const HOUR_WIDTH = 40;

/**
 * One dot for each call at its time, for as few calls that no hour can be called busy yet. One stop
 * for the Tab key, and the arrow keys go from call to call. A finger opens the whole day instead.
 */
export function CallDots({ label, calls, hrefFor, hrefForDay }: CallDotsProps) {
  const { ref, width } = useWidth<HTMLDivElement>();
  const hintId = useId();
  const svg = useRef<SVGSVGElement>(null);
  const [stop, setStop] = useState<string | null>(null);
  const rows = dayRowsOf(calls);
  const shown = rows.flatMap((row) => row.calls);
  if (shown.length === 0) return null;
  const { first, last } = hoursOf(shown);
  const right = Math.max(LEFT + EDGE, width - EDGE);
  const placeOf = (hour: number) =>
    LEFT + EDGE + ((hour - first) / (last - first)) * (right - LEFT - EDGE);
  const placed = rows.map(({ calls }) =>
    placesIn(
      calls.map(({ at }) => placeOf(hourAt(at))),
      LEFT + EDGE,
      right,
    ),
  );
  const spots = rows.flatMap(({ calls }, row) =>
    (placed[row]?.places ?? []).flatMap((at, index) => {
      const call = calls[index];
      return call ? [{ row, at, call }] : [];
    }),
  );
  const current = spots.some(({ call }) => call.id === stop) ? stop : spots.at(-1)?.call.id;

  function onKeyDown(event: KeyboardEvent): void {
    const from = spots.find(({ call }) => call.id === current);
    const to = from && spotAfter(spots, from, event.key);
    if (!to) return;
    event.preventDefault();
    svg.current?.querySelector<SVGElement>(`[data-call="${to.call.id}"]`)?.focus();
  }

  return (
    <div ref={ref} className="call-dots">
      <p id={hintId} className="visually-hidden">
        {dots.keys}
      </p>
      {width > 0 && (
        <svg
          ref={svg}
          width={width}
          height={rows.length * ROW.step + 16}
          role="group"
          aria-label={label}
          aria-describedby={hintId}
          onKeyDown={onKeyDown}
        >
          {rows.map((row, index) => (
            <DayLine
              key={row.day}
              row={row}
              top={index * ROW.step}
              width={width}
              hidden={placed[index]?.hidden ?? 0}
              href={hrefForDay(row.day)}
            />
          ))}
          {spots.map(({ row, at, call }) => (
            <Link
              key={call.id}
              href={hrefFor(call.id)}
              className="call-dot"
              data-call={call.id}
              tabIndex={call.id === current ? 0 : -1}
              aria-label={call.label}
              onFocus={() => setStop(call.id)}
            >
              <title>{call.label}</title>
              <circle className="dot-room" cx={at} cy={row * ROW.step + ROW.height / 2} r={9.5} />
              <circle
                className={`data ${call.look}`}
                cx={at}
                cy={row * ROW.step + ROW.height / 2}
                r={RADIUS}
              />
            </Link>
          ))}
          <Hours first={first} last={last} placeOf={placeOf} y={rows.length * ROW.step + 10} />
        </svg>
      )}
    </div>
  );
}

interface DayLineProps {
  row: DayRow<CallDot>;
  top: number;
  width: number;
  hidden: number;
  href: string;
}

/** The ground of a day. For a finger, and for the calls that have no room of their own. */
function DayLine({ row: { day }, top, width, hidden, href }: DayLineProps) {
  const name = nameOf(day);
  return (
    <>
      <Link href={href} className="dot-day" tabIndex={-1} aria-hidden="true">
        <rect className="dot-target" y={top - 4} width={width} height={ROW.step} />
        <rect x={LEFT} y={top} width={width - LEFT} height={ROW.height} rx={8} />
        <text y={top + ROW.height / 2} dy="0.35em">
          {name}
        </text>
      </Link>
      {hidden > 0 && (
        <Link href={href} className="dot-more" aria-label={dots.moreOn(hidden, name)}>
          <text x={width - EDGE} y={top + ROW.height / 2} dy="0.35em" textAnchor="end">
            {dots.more(hidden)}
          </text>
        </Link>
      )}
    </>
  );
}

/** "Today" or "Sat 26": the axis is short, and the month stands in the bar of the page. */
function nameOf(day: string): string {
  const name = dayName(day);
  if (!/\d/.test(name)) return name;
  const weekday = WEEKDAYS[new Date(day).getUTCDay()]?.short ?? "";
  return `${weekday} ${Number(day.slice(8))}`;
}

interface HoursProps {
  first: number;
  last: number;
  placeOf: (hour: number) => number;
  y: number;
}

function Hours({ first, last, placeOf, y }: HoursProps) {
  const room = placeOf(first + 1) - placeOf(first);
  const every = Math.max(1, Math.ceil(HOUR_WIDTH / (room * EVERY_HOURS))) * EVERY_HOURS;
  const hours = Array.from({ length: last - first + 1 }, (_, index) => first + index);
  return (
    <g aria-hidden="true">
      {hours
        .filter((hour) => (hour - first) % every === 0)
        .map((hour) => (
          <text key={hour} x={placeOf(hour)} y={y} textAnchor={edgeOf(hour, first, last)}>
            {hour % 24 === 0 || hour === 12 ? shortClock(hour) : clock(hour)}
          </text>
        ))}
    </g>
  );
}

/** The first and the last hour stay inside the picture. */
function edgeOf(hour: number, first: number, last: number) {
  if (hour === first) return "start";
  return hour === last ? "end" : "middle";
}

function shortClock(hour: number): string {
  return hour === 12 ? "12 pm" : "12 am";
}
