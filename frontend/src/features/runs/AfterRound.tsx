import { useEffect, useRef } from "react";
import type { Schemas } from "../../api/client.ts";
import { urlOf } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import { callPeople } from "./handOver.ts";
import { notReachedIn, reachedIn } from "./progress.ts";
import { peopleNotReached } from "./queries.ts";
import { daysOfRound } from "./roundDays.ts";

type Run = Schemas["RunSummary"];

const { runs } = strings;

/** To the answers on the dashboard. Nothing while nobody was reached. */
export function WhatTheySaid({ run }: { run: Run }) {
  if (reachedIn(run.counts) === 0) return null;
  const { first, last } = daysOfRound(run);
  return (
    <Link
      className="text-link"
      href={urlOf("/dashboard", { query: { playbook: run.playbook_id, from: first, to: last } })}
      aria-label={runs.whatTheySaidOf(run.playbook)}
    >
      {runs.whatTheySaid}
    </Link>
  );
}

/** Opens a new round with everyone who was not reached. It starts nothing. */
export function PlanAgain({ run }: { run: Run }) {
  const isOwner = useUser().role === "owner";
  const count = notReachedIn(run.counts);
  // Whoever left the page meanwhile stays where they went.
  const isHere = useRef(true);
  useEffect(() => {
    isHere.current = true;
    return () => {
      isHere.current = false;
    };
  }, []);
  const plan = useSubmit({
    send: () => peopleNotReached(run.id),
    onSuccess: (people) => {
      if (isHere.current) callPeople(people);
    },
  });
  if (!isOwner || run.state !== "finished" || count === 0) return null;
  return (
    <>
      <Button size="small" isBusy={plan.isBusy} onClick={() => plan.submit()}>
        {runs.planAgain(count)}
      </Button>
      <ErrorNotice error={plan.error} />
    </>
  );
}
