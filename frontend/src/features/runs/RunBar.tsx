import type { Schemas } from "../../api/client.ts";
import { Swatch } from "../../components/charts/DayBars.tsx";
import { Pips } from "../../components/charts/Pips.tsx";
import { totalOf } from "../../components/charts/parts.ts";
import { partsOf } from "./progress.ts";
import { nameOfState } from "./RunStateTag.tsx";

type Run = Pick<Schemas["RunSummary"], "counts" | "state">;

/** From here on a bar, which can move while the calls are under way. */
const MOST_PIPS = 24;

/** What became of everyone in a run: a mark for each person, or one bar for many. The words below it say the same. */
export function RunBar({ run, isLarge = false }: { run: Run; isLarge?: boolean }) {
  const parts = partsOf(run.counts);
  const people = totalOf(parts);
  return (
    <div className={isLarge ? "run-bar large" : "run-bar"}>
      {people <= MOST_PIPS ? (
        <Pips parts={parts} />
      ) : (
        <svg viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true">
          {parts.map(({ state, look, start, width }) => (
            <rect key={state} className={`data ${look}`} x={start} width={width} height="8" />
          ))}
        </svg>
      )}
      <ul className="legend">
        {parts.map((part) => (
          <li key={part.state}>
            <span>
              <Swatch look={part.look} />
              {nameOfState(part.state, run.state)} <strong>{part.count}</strong>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
