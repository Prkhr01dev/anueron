import { useState } from "react";
import { Link } from "../../app/router.tsx";
import { strings } from "../../strings/index.ts";
import type { Days } from "../period.ts";
import { Section } from "../Section.tsx";
import {
  DayBars,
  LineSwatch,
  nameOf,
  Swatch,
  type Before,
  type DayValues,
  type Series,
} from "./DayBars.tsx";

const { charts } = strings;

interface DayChartProps<Key extends string> {
  title: string;
  series: readonly Series<Key>[];
  days: readonly DayValues<Key>[];
  /** The records behind a number: of one bar, or of the whole period. Of one part, or of all. */
  hrefFor: (part: Key | null, span: Days | null) => string;
  /** How many there were as many days before these, for a thin line. */
  before?: Before | undefined;
  /** Something to know about these days. */
  note?: string | undefined;
}

/** A card with bars over time and their legend, and the same numbers as a table. */
export function DayChart<Key extends string>(props: DayChartProps<Key>) {
  const { title, series, days, hrefFor, before, note } = props;
  const [isTable, setIsTable] = useState(false);
  return (
    <Section
      title={title}
      aside={
        <button
          type="button"
          className="text-link small"
          aria-pressed={isTable}
          onClick={() => setIsTable(!isTable)}
        >
          {charts.showTable}
        </button>
      }
      foot={
        <>
          <ul className="legend">
            {series.map(({ key, label, look }) => (
              <li key={key}>
                <Link href={hrefFor(key, null)}>
                  <Swatch look={look} />
                  {label} <strong>{days.reduce((sum, { values }) => sum + values[key], 0)}</strong>
                </Link>
              </li>
            ))}
            {before && (
              <li>
                <span>
                  <LineSwatch />
                  {before.label}
                </span>
              </li>
            )}
          </ul>
          {note && <span>{note}</span>}
        </>
      }
    >
      {isTable ? (
        <DayTable {...props} />
      ) : (
        <DayBars
          label={title}
          series={series}
          days={days}
          before={before}
          hrefFor={(span) => hrefFor(null, span)}
        />
      )}
    </Section>
  );
}

/** The newest first, as in every list. */
function DayTable<Key extends string>({
  title,
  series,
  days,
  hrefFor,
  before,
}: DayChartProps<Key>) {
  return (
    <div className="day-table" tabIndex={0} role="region" aria-label={title}>
      <table>
        <thead>
          <tr>
            <th scope="col">{charts.dayColumn}</th>
            {series.map(({ key, label }) => (
              <th key={key} scope="col">
                {label}
              </th>
            ))}
            {before && <th scope="col">{before.label}</th>}
          </tr>
        </thead>
        <tbody>
          {days.toReversed().map(({ span, values }, index) => (
            <tr key={span.first}>
              <th scope="row">{nameOf(span)}</th>
              {series.map(({ key }) => (
                <td key={key}>
                  {values[key] > 0 ? <Link href={hrefFor(key, span)}>{values[key]}</Link> : 0}
                </td>
              ))}
              {before && <td>{before.values.at(-1 - index) ?? 0}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
