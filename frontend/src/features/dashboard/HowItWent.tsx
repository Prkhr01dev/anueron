import type { Schemas } from "../../api/client.ts";
import { Swatch } from "../../components/charts/DayBars.tsx";
import { DayChart } from "../../components/charts/DayChart.tsx";
import { StageBars } from "../../components/charts/StageBars.tsx";
import { Section } from "../../components/Section.tsx";
import { todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { barsOf, OUTCOMES, pathOf, type PathStep, type StepName } from "./figures.ts";
import { listOf, type Scope } from "./queries.ts";

const { went } = strings.dashboard;

interface FiguresProps {
  figures: Schemas["CallFigures"];
  scope: Scope;
}

const STEP_FILTERS: Record<StepName, Record<string, string>> = {
  calls: { outcome: "attempted" },
  completed: { step: "completed" },
  with_request: { step: "request" },
  with_approved_request: { step: "approved" },
  with_order: { step: "order" },
};

/** How many calls got how far. */
export function CallToOrder({ figures: { path }, scope }: FiguresProps) {
  return (
    <Section
      title={went.path}
      note={went.pathNote}
      foot={
        <ul className="legend">
          <li>
            <span>
              <Swatch look="completed" />
              {went.reached}
            </span>
          </li>
          {path.waiting > 0 && (
            <li>
              <span>
                <Swatch look="waiting" />
                {went.stillWaits}
              </span>
            </li>
          )}
        </ul>
      }
    >
      <StageBars
        label={went.path}
        stages={pathOf(path).map((step) => ({
          key: step.name,
          label: went.steps[step.name],
          value: step.calls,
          href: listOf("/calls", scope, STEP_FILTERS[step.name]),
          waiting: step.name === "with_approved_request" ? path.waiting : 0,
          note: noteOf(step, path.waiting),
          isWorst: step.isWorst,
        }))}
      />
    </Section>
  );
}

/** Nobody is not worth a line. */
function noteOf({ name, gone, lost }: PathStep, waiting: number): string | null {
  if (name === "calls") return null;
  if (name !== "with_approved_request") return gone > 0 ? went.rest[name](gone) : null;
  const parts = [waiting > 0 && went.rest.waiting(waiting), lost > 0 && went.rest.declined(lost)];
  return parts.filter(Boolean).join(", ") || null;
}

export function CallsEachDay({ figures: { days, previous }, scope }: FiguresProps) {
  const bars = barsOf(days, previous.days);
  const isWeekly = bars.length < days.length;
  // Only a colour that is drawn needs its name.
  const drawn = OUTCOMES.filter((outcome) => days.some((day) => day[outcome] > 0));
  return (
    <DayChart
      title={isWeekly ? went.byWeek : went.byDay}
      series={drawn.map((key) => ({ key, look: key, label: went.outcomes[key] }))}
      days={bars}
      before={
        previous.path.calls > 0
          ? { label: went.before, values: bars.map(({ before }) => before) }
          : undefined
      }
      note={scope.days.last === todayInIndia() ? went.stillToday : undefined}
      hrefFor={(outcome, span) =>
        listOf("/calls", span ? { ...scope, days: span } : scope, {
          outcome: outcome ?? "attempted",
        })
      }
    />
  );
}
