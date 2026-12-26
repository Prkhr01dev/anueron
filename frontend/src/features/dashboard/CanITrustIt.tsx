import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Swatch } from "../../components/charts/DayBars.tsx";
import { lengthOf } from "../../components/period.ts";
import { formatPaise, humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { Part, Question } from "./Block.tsx";
import { percentOf } from "./figures.ts";
import { decidedListOf, listOf, qualityQuery, type Scope } from "./queries.ts";

const { trust } = strings.dashboard;

type Quality = Schemas["QualityFigures"];
type Counts = Schemas["QualityCounts"];
type Status = Schemas["ValueStatus"];

/** In the order of the bar, with the colour of each part. */
const STATUSES: readonly { status: Status; look: string }[] = [
  { status: "verified", look: "completed" },
  { status: "not_stated", look: "ended_early" },
  { status: "needs_review", look: "not_reached" },
  { status: "refused", look: "processing" },
];

/** Section 6. */
export function CanITrustIt({ scope }: { scope: Scope }) {
  const query = useQuery(qualityQuery(scope));
  return (
    <Question title={trust.title}>
      <Part name={trust.part} query={query}>
        {(quality) => (
          <div className={quality.costs ? "dash-thirds" : "dash-pair"}>
            <Values quality={quality} scope={scope} />
            <Decisions quality={quality} scope={scope} />
            {quality.costs && <Costs costs={quality.costs} />}
          </div>
        )}
      </Part>
    </Question>
  );
}

interface PartProps {
  quality: Quality;
  scope: Scope;
}

function countOf({ values }: Counts, status: Status): number {
  return values.find((each) => each.status === status)?.values ?? 0;
}

function valuesIn({ values }: Counts): number {
  return values.reduce((sum, { values }) => sum + values, 0);
}

function Values({ quality: { now, previous }, scope }: PartProps) {
  const all = valuesIn(now);
  if (all === 0) return <p className="muted">{trust.none}</p>;
  const before = percentOf(countOf(previous, "verified"), valuesIn(previous));
  const parts = STATUSES.map((each, index) => ({
    ...each,
    values: countOf(now, each.status),
    below: STATUSES.slice(0, index).reduce((sum, { status }) => sum + countOf(now, status), 0),
  }));
  return (
    <section aria-label={trust.values(all)}>
      <h3>{trust.values(all)}</h3>
      {/* Only repeats the numbers below it. */}
      <svg className="value-bar" viewBox="0 0 100 12" preserveAspectRatio="none" aria-hidden="true">
        {parts.map(({ status, look, values, below }) => (
          <rect
            key={status}
            className={`data ${look}`}
            x={(below / all) * 100}
            width={Math.max(0, (values / all) * 100 - 0.4)}
            height="12"
          />
        ))}
      </svg>
      <ul className="value-parts">
        {parts.map(({ status, look, values }) => (
          <li key={status}>
            <Link href={listOf("/calls", scope, { value: status })}>
              <Swatch look={look} />
              <span>{trust.statuses[status]}</span>
              <strong>{values}</strong>
            </Link>
          </li>
        ))}
      </ul>
      <p className="faint small">{trust.verifiedBefore(before, lengthOf(scope.days))}</p>
    </section>
  );
}

function Decisions({ quality: { now, previous, changed_fields }, scope }: PartProps) {
  const { approved, changed, decided, median_seconds_to_decide: median } = now;
  const before = previous.median_seconds_to_decide;
  const field = changed_fields[0]?.field;
  return (
    <section aria-label={trust.decisions}>
      <h3>{trust.decisions}</h3>
      {approved === 0 ? (
        <p className="muted">{trust.noneApproved}</p>
      ) : (
        <>
          <p className="dash-figure">
            <Link href={decidedListOf(scope, { status: "approved", changed: "yes" })}>
              {trust.changed(changed, approved)}
            </Link>
          </p>
          <p className="muted">
            {trust.changedNote(approved, field ? humanise(field).toLowerCase() : null)}
          </p>
        </>
      )}
      {median === null ? (
        <p className="muted">{trust.fewDecisions(decided)}</p>
      ) : (
        <>
          <p className="dash-figure">{formatLong(median)}</p>
          <p className="muted">
            {trust.medianNote(decided)}{" "}
            {before !== null && trust.medianBefore(formatLong(before), lengthOf(scope.days))}
          </p>
        </>
      )}
    </section>
  );
}

function Costs({ costs }: { costs: Schemas["Costs"] }) {
  const { calls_paise, models_paise, spent_paise, cap_paise } = costs;
  return (
    <section aria-label={trust.costs}>
      <h3>{trust.costs}</h3>
      <p className="dash-figure">{formatPaise(calls_paise + models_paise)}</p>
      <p className="muted">
        {trust.costParts(formatPaise(calls_paise), formatPaise(models_paise))}
      </p>
      <p className="dash-figure">{formatPaise(cap_paise)}</p>
      <p className="muted">{trust.ofCap(formatPaise(spent_paise))}</p>
    </section>
  );
}

/** Whole minutes up to two hours, and after that whole hours or days. */
function formatLong(seconds: number): string {
  const minutes = Math.round(seconds / 60);
  if (minutes < 120) return trust.minutes(minutes);
  const hours = Math.round(minutes / 60);
  return hours < 48 ? trust.hours(hours) : trust.days(Math.round(hours / 24));
}
