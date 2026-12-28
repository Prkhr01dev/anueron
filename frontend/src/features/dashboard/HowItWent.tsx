import type { UseQueryResult } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { DayChart } from "../../components/charts/DayChart.tsx";
import { PathChart } from "../../components/charts/PathChart.tsx";
import { formatDays, lengthOf, type Days } from "../../components/period.ts";
import { todayInIndia } from "../../format.ts";
import { dayAfter } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { Part } from "./Block.tsx";
import { FEWEST_FOR_CHARTS } from "./callRows.ts";
import { barsOf, linked, OUTCOMES, pathOf, type StepName } from "./figures.ts";
import { listOf, type Scope } from "./queries.ts";

type Figures = Schemas["CallFigures"];

const { went } = strings.dashboard;

interface HowItWentProps {
  query: UseQueryResult<Figures>;
  scope: Scope;
}

/** Section 2: the sentence, how far calls get, and when they were. */
export function HowItWent({ query, scope }: HowItWentProps) {
  return (
    <section aria-label={went.title}>
      <Part name={went.title} query={query} lines={9}>
        {(figures) => {
          const { path, previous } = figures;
          if (path.calls === 0) {
            return (
              <h2 className="dash-sentence">
                {went.none(lengthOf(scope.days))} <span className="muted">{went.noneNext}</span>
              </h2>
            );
          }
          const hasBefore = previous.path.calls > 0;
          const notes = [
            hasBefore &&
              went.compared(
                path.calls,
                { ...previous.path, orders: previous.orders },
                formatDays(daysBefore(scope.days)),
              ),
            scope.days.last === todayInIndia() && went.stillToday,
          ].filter(Boolean);
          return (
            <>
              <Sentence figures={figures} scope={scope} />
              {notes.length > 0 && <p className="muted">{notes.join(" ")}</p>}
              {path.calls >= FEWEST_FOR_CHARTS && <Charts figures={figures} scope={scope} />}
            </>
          );
        }}
      </Part>
    </section>
  );
}

function daysBefore({ first, last }: Days): Days {
  return { first: dayAfter(first, -lengthOf({ first, last })), last: dayAfter(first, -1) };
}

interface FiguresProps {
  figures: Figures;
  scope: Scope;
}

/** The server's own sentence. Each of its figures opens the records it counts. */
function Sentence({ figures: { headline, path, orders, waiting }, scope }: FiguresProps) {
  const parts = linked(headline, [
    {
      text: went.figures.calls(path.calls),
      href: listOf("/calls", scope, { outcome: "attempted" }),
    },
    {
      text: went.figures.completed(path.completed),
      href: listOf("/calls", scope, { outcome: "completed" }),
    },
    { text: went.figures.orders(orders), href: listOf("/orders", scope) },
    { text: went.figures.waiting(waiting), href: listOf("/approvals", scope) },
  ]);
  return (
    <h2 className="dash-sentence">
      {parts.map((part) =>
        typeof part === "string" ? (
          part
        ) : (
          <Link key={part.text} href={part.href}>
            {part.text}
          </Link>
        ),
      )}
    </h2>
  );
}

const STEP_FILTERS: Record<StepName, Record<string, string>> = {
  calls: { outcome: "attempted" },
  completed: { step: "completed" },
  with_request: { step: "request" },
  with_approved_request: { step: "approved" },
  with_order: { step: "order" },
};

function Charts({ figures: { days, path, previous }, scope }: FiguresProps) {
  const bars = barsOf(days, previous.days);
  const isWeekly = bars.length < days.length;
  // Only a colour that is drawn needs its name. The three usual outcomes always have theirs.
  const drawn = OUTCOMES.filter(
    (outcome) => outcome !== "processing" || days.some(({ processing }) => processing > 0),
  );
  return (
    <div className="dash-pair even">
      <section aria-label={went.path}>
        <div className="dash-sub">
          <h3>{went.path}</h3>
          <span className="faint small">{went.pathNote}</span>
        </div>
        <PathChart
          label={went.path}
          points={pathOf(path).map(({ name, calls, gone, lost, isWorst }) => ({
            key: name,
            label: went.steps[name],
            value: calls,
            href: listOf("/calls", scope, STEP_FILTERS[name]),
            rest:
              name === "calls"
                ? null
                : name === "with_approved_request"
                  ? went.rest[name](lost, path.waiting)
                  : went.rest[name](gone),
            isWorst,
          }))}
        />
      </section>
      <DayChart
        title={isWeekly ? went.byWeek : went.byDay}
        series={drawn.map((key) => ({ key, look: key, label: went.outcomes[key] }))}
        days={bars}
        before={
          previous.path.calls > 0
            ? { label: went.before, values: bars.map(({ before }) => before) }
            : undefined
        }
        hrefFor={(outcome, span) =>
          listOf("/calls", span ? { ...scope, days: span } : scope, {
            outcome: outcome ?? "attempted",
          })
        }
      />
    </div>
  );
}
