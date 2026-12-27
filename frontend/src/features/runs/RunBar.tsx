import type { Schemas } from "../../api/client.ts";
import { Swatch } from "../../components/charts/DayBars.tsx";
import { partsOf } from "./progress.ts";
import { nameOfState } from "./RunStateTag.tsx";

type Run = Pick<Schemas["RunSummary"], "counts" | "state">;

/** What became of everyone in a run, as one bar. The words below it say the same. */
export function RunBar({ run, isLarge = false }: { run: Run; isLarge?: boolean }) {
  const parts = partsOf(run.counts);
  return (
    <div className={isLarge ? "run-bar large" : "run-bar"}>
      <svg viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true">
        {parts.map(({ state, look, start, width }) => (
          <rect key={state} className={`data ${look}`} x={start} width={width} height="8" />
        ))}
      </svg>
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
