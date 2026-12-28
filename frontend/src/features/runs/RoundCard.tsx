import { useId } from "react";
import type { Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { PlanAgain, WhatTheySaid } from "./AfterRound.tsx";
import { reachedIn } from "./progress.ts";
import { RunBar } from "./RunBar.tsx";
import { RunStateTag } from "./RunStateTag.tsx";

const { runs } = strings;

/** One call round while there are few. The whole card opens it. */
export function RoundCard({ run }: { run: Schemas["RunSummary"] }) {
  const id = useId();
  return (
    <section className="card framed round-card" aria-labelledby={id}>
      <header className="card-head">
        <h2 id={id}>
          <Link className="opens" href={href("/runs/:id", { id: run.id })}>
            <PlainText text={run.playbook} />
          </Link>
        </h2>
        <span className="card-note">{formatDayTime(run.created_at)}</span>
        <RunStateTag state={run.state} />
      </header>
      <div className="card-body">
        <p>
          <strong className="round-figure">
            {runs.reachedOf(reachedIn(run.counts), run.people)}
          </strong>{" "}
          {runs.reachedWord}
        </p>
        <RunBar run={run} />
      </div>
      <footer className="card-foot">
        <WhatTheySaid run={run} />
        <PlanAgain run={run} />
      </footer>
    </section>
  );
}
