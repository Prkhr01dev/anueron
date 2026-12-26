import { useId, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "../../app/router.tsx";
import { formatDate, formatShortDay, WEEKDAYS } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import type { Days } from "../period.ts";
import {
  bandsFor,
  heightOf,
  labelledBands,
  linePath,
  stackOf,
  ticksFor,
  type Bands,
} from "./scale.ts";
import { useWidth } from "./useWidth.ts";

const { charts } = strings;

const HEIGHT = 230;
const MARGIN = { top: 12, right: 0, bottom: 40, left: 26 };
const LABEL_WIDTH = 58;
const NAMED_WIDTH = 30;
/** Up to this many days each has its weekday. */
const NAMED_DAYS = 7;
const TIP = { width: 184, line: 20, padding: 72 };

export interface Series<Key extends string> {
  key: Key;
  label: string;
  /** Names its colour in charts.css. */
  look: string;
}

/** One bar: a day, or a few of them when there are too many days for a bar each. */
export interface DayValues<Key extends string> {
  span: Days;
  values: Readonly<Record<Key, number>>;
}

/** One number for each bar, from as many days earlier. */
export interface Before {
  label: string;
  values: readonly number[];
}

interface DayBarsProps<Key extends string> {
  /** What is counted, such as "Calls". */
  label: string;
  /** From the bottom of each bar to its top. */
  series: readonly Series<Key>[];
  days: readonly DayValues<Key>[];
  hrefFor: (span: Days) => string;
  before?: Before | undefined;
}

/**
 * A row of bars over time. It is one stop for the Tab key, and the arrow keys go from day to day.
 * A click or Enter opens the records of a day. On a touch screen the first tap shows its numbers.
 */
export function DayBars<Key extends string>({
  label,
  series,
  days,
  hrefFor,
  before,
}: DayBarsProps<Key>) {
  const { ref, width } = useWidth<HTMLDivElement>();
  const hintId = useId();
  const svg = useRef<SVGSVGElement>(null);
  const [shown, setShown] = useState<number | null>(null);
  /** Where Tab comes back to. The newest day at first. */
  const [stop, setStop] = useState(days.length - 1);
  const current = Math.min(stop, days.length - 1);
  /** What was open when a finger came down. The focus it brings opens the tip before the click. */
  const shownBefore = useRef<number | null>(null);

  const keys = series.map(({ key }) => key);
  const totals = days.map(({ values }) => keys.reduce((sum, key) => sum + values[key], 0));
  const ticks = ticksFor(Math.max(0, ...totals, ...(before?.values ?? [])));
  const highest = ticks.at(-1) ?? 1;
  const plot = {
    width: Math.max(0, width - MARGIN.left - MARGIN.right),
    height: HEIGHT - MARGIN.top - MARGIN.bottom,
  };
  const unit = plot.height / highest;
  const bands = bandsFor(plot.width, days.length);
  const active = shown === null ? undefined : days[shown];

  function onKeyDown(event: KeyboardEvent): void {
    if (event.key === "Escape") setShown(null);
    const last = days.length - 1;
    const target = {
      ArrowLeft: Math.max(0, current - 1),
      ArrowRight: Math.min(last, current + 1),
      Home: 0,
      End: last,
    }[event.key];
    if (target === undefined) return;
    event.preventDefault();
    svg.current?.querySelectorAll<SVGElement>("a")[target]?.focus();
  }

  return (
    <div ref={ref} className="chart">
      <p id={hintId} className="visually-hidden">
        {charts.keys}
      </p>
      {width > 0 && (
        <svg
          ref={svg}
          width={width}
          height={HEIGHT}
          role="group"
          aria-label={label}
          aria-describedby={hintId}
          onKeyDown={onKeyDown}
          onPointerLeave={({ pointerType }) => {
            if (pointerType === "mouse") setShown(null);
          }}
        >
          <g transform={`translate(${MARGIN.left} ${MARGIN.top})`}>
            <Axes ticks={ticks} unit={unit} plot={plot} days={days} bands={bands} />
            {days.map(({ span, values }, index) => (
              <Link
                key={span.first}
                href={hrefFor(span)}
                className={index === shown ? "day-bar shown" : "day-bar"}
                tabIndex={index === current ? 0 : -1}
                aria-label={charts.day(nameOf(span), wordsFor(series, values, before, index))}
                onFocus={() => {
                  setStop(index);
                  setShown(index);
                }}
                onBlur={() => setShown(null)}
                onPointerEnter={({ pointerType }) => {
                  if (pointerType === "mouse") setShown(index);
                }}
                onPointerDown={() => {
                  shownBefore.current = shown;
                }}
                onClickCapture={(event) => {
                  const isTouch = (event.nativeEvent as PointerEvent).pointerType === "touch";
                  if (!isTouch || shownBefore.current === index) return;
                  event.preventDefault();
                  event.stopPropagation();
                  setShown(index);
                }}
              >
                <rect
                  className="day-slot"
                  x={bands.step * index}
                  y={0}
                  width={bands.step}
                  height={plot.height}
                  rx={4}
                />
                {stackOf(keys, values).map(({ key, value, below, isTop }) => {
                  const height = heightOf(value, unit, isTop);
                  const bottom = plot.height - below * unit;
                  return (
                    <rect
                      key={key}
                      className={`data ${series.find((each) => each.key === key)?.look ?? ""}`}
                      x={bands.left(index)}
                      y={bottom - height}
                      width={bands.barWidth}
                      height={height}
                      rx={Math.min(bands.barWidth > 8 ? 3 : 1.5, height / 2)}
                    />
                  );
                })}
              </Link>
            ))}
            {before && (
              <path
                className="before"
                aria-hidden="true"
                d={linePath(before.values, bands.center, (value) => plot.height - value * unit)}
              />
            )}
            {active && shown !== null && (
              <Tip
                series={series}
                day={active}
                total={totals[shown] ?? 0}
                before={before && { label: before.label, value: before.values[shown] ?? 0 }}
                x={tipLeft(bands.center(shown), bands.barWidth, plot.width)}
              />
            )}
          </g>
        </svg>
      )}
    </div>
  );
}

interface AxesProps {
  ticks: readonly number[];
  unit: number;
  plot: { width: number; height: number };
  days: readonly { span: Days }[];
  bands: Bands;
}

function Axes({ ticks, unit, plot, days, bands }: AxesProps) {
  return (
    <g className="axes" aria-hidden="true">
      {ticks.map((tick) => {
        const y = Math.round(plot.height - tick * unit) + 0.5;
        return (
          <g key={tick}>
            <line
              className={tick === 0 ? "base" : undefined}
              x1={0}
              x2={plot.width}
              y1={y}
              y2={y}
            />
            <text x={-8} y={y} dy="0.35em" textAnchor="end">
              {tick}
            </text>
          </g>
        );
      })}
      {labelledBands(
        days.length,
        bands.step,
        days.length <= NAMED_DAYS ? NAMED_WIDTH : LABEL_WIDTH,
      ).map((index) => {
        const day = days[index];
        if (!day) return null;
        const { first } = day.span;
        const isNamed = days.length <= NAMED_DAYS;
        // The last label would otherwise be cut by the edge.
        const isLast = index === days.length - 1 && bands.step < LABEL_WIDTH && !isNamed;
        const place = {
          x: isLast ? plot.width : bands.center(index),
          textAnchor: isLast ? "end" : "middle",
        } as const;
        return (
          <g key={first}>
            <text {...place} y={plot.height + 20}>
              {isNamed ? weekdayOf(first).short : formatShortDay(first)}
            </text>
            {isNamed && (
              <text {...place} className="faint" y={plot.height + 36}>
                {Number(first.slice(8))}
              </text>
            )}
          </g>
        );
      })}
    </g>
  );
}

function weekdayOf(day: string) {
  return WEEKDAYS[new Date(day).getUTCDay()] ?? { short: "", long: "" };
}

/** Of one bar: its day with the weekday, or the week it stands for. */
export function nameOf({ first, last }: Days): string {
  return first === last
    ? `${weekdayOf(first).short}, ${formatDate(first)}`
    : charts.weekFrom(formatDate(first));
}

/** Beside the bar, on the side that has room. */
function tipLeft(center: number, barWidth: number, width: number): number {
  const gap = barWidth / 2 + 10;
  const right = center + gap;
  const left = center - gap - TIP.width;
  if (right + TIP.width <= width) return right;
  return left >= 0 ? left : Math.max(0, Math.min(center - TIP.width / 2, width - TIP.width));
}

interface TipProps<Key extends string> {
  series: readonly Series<Key>[];
  day: DayValues<Key>;
  total: number;
  before: { label: string; value: number } | undefined;
  x: number;
}

/** Repeats what the bar's own name says, so screen readers skip it. */
function Tip<Key extends string>({ series, day, total, before, x }: TipProps<Key>) {
  return (
    <foreignObject
      className="tip-place"
      x={x}
      y={0}
      width={TIP.width}
      height={(series.length + (before ? 1 : 0)) * TIP.line + TIP.padding}
      aria-hidden="true"
    >
      <div className="tip">
        <p className="tip-title">
          {nameOf(day.span)} {series.length > 1 && <strong>{total}</strong>}
        </p>
        <ul>
          {series.map(({ key, label }) => (
            <li key={key}>
              {label} <strong>{day.values[key]}</strong>
            </li>
          ))}
          {before && (
            <li>
              {before.label} <strong>{before.value}</strong>
            </li>
          )}
        </ul>
        <p className="touch-only small">{charts.tapAgain}</p>
      </div>
    </foreignObject>
  );
}

export function Swatch({ look }: { look: string }) {
  return (
    <svg className="swatch" width="10" height="10" aria-hidden="true">
      <rect className={`data ${look}`} width="10" height="10" rx="2" />
    </svg>
  );
}

export function LineSwatch() {
  return (
    <svg className="swatch" width="10" height="10" aria-hidden="true">
      <path className="before" d="M0 5h10" />
    </svg>
  );
}

function wordsFor<Key extends string>(
  series: readonly Series<Key>[],
  values: Readonly<Record<Key, number>>,
  before: Before | undefined,
  index: number,
): string {
  const words = series.map(({ key, label }) => `${label} ${values[key]}`);
  if (before) words.push(`${before.label} ${before.values[index] ?? 0}`);
  return words.join(", ");
}
