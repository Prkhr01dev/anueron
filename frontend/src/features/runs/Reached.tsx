import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";
import { reachedIn } from "./progress.ts";

const { runs } = strings;

/** The figure of a round: how many people picked up. */
export function Reached({ run }: { run: Pick<Schemas["RunSummary"], "counts" | "people"> }) {
  return (
    <p>
      <strong className="round-figure">{runs.reachedOf(reachedIn(run.counts), run.people)}</strong>{" "}
      {runs.reachedWord}
    </p>
  );
}
