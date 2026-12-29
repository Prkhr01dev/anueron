import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { Form } from "../../components/Form.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";
import { CallNotes } from "../calls/CallNotes.tsx";
import { LiveCall } from "../calls/LiveCall.tsx";
import { notesBefore } from "../calls/notesBefore.ts";
import { SETUP_ID, useTestCall } from "../calls/useTestCall.ts";
import { describe } from "../contacts/describe.ts";
import { planQuery } from "../plan/queries.ts";
import { planStateOf } from "../plan/state.ts";
import { RUNS_KEY } from "./queries.ts";

const { calls, plan: words, runs } = strings;

interface RunCallProps {
  run: Schemas["RunSummary"];
  person: Schemas["PersonInRun"];
  onClose: () => void;
}

/** One person of a run, called in the browser. Closing it ends the call. */
export function RunCall({ run, person, onClose }: RunCallProps) {
  const client = useQueryClient();
  const { call, error, start, end, setMuted } = useTestCall();
  function close(): void {
    void client.invalidateQueries({ queryKey: RUNS_KEY });
    onClose();
  }
  return (
    <Page title={runs.call.title(describe(person))} tab={calls.call} intro={runs.run.nextHint}>
      {call ? (
        <LiveCall
          call={call}
          onEnd={end}
          onMute={setMuted}
          back={runs.call.back}
          onAnother={close}
        />
      ) : (
        <Section title={calls.test.before} headingId={SETUP_ID}>
          <Before
            error={error}
            onClose={close}
            onStart={() =>
              void start({
                playbook_id: run.playbook_id,
                version: run.playbook_version,
                run_person: { run_id: run.id, contact_id: person.id },
              })
            }
          />
        </Section>
      )}
    </Page>
  );
}

interface BeforeProps {
  error: Error | null;
  onStart: () => void;
  onClose: () => void;
}

function Before({ error, onStart, onClose }: BeforeProps) {
  const { data: plan, error: planError } = useQuery(planQuery);
  const planState = planStateOf({ data: plan, error: planError });
  const back = <Button onClick={onClose}>{runs.call.back}</Button>;
  if (planState === "loading") return <Bones />;
  if (planState === "used") {
    return (
      <>
        <Notice>{words.callUsed}</Notice>
        <div className="actions">
          {back}
          <Link className="button dark" href="/plan">
            {words.seePlans}
          </Link>
        </div>
      </>
    );
  }
  return (
    <Form error={error} onSubmit={onStart}>
      {plan?.kind === "free" && (
        <div>
          <p className="font-semibold">
            {words.callsLeft(plan.free_calls_left ?? 0, plan.call_minutes)}
          </p>
          <p className="text-muted-foreground">{words.whenUsed}</p>
        </div>
      )}
      <CallNotes
        notes={[
          { icon: "mic", text: calls.test.microphone },
          ...notesBefore(planState),
          { icon: "history", text: runs.call.counts },
        ]}
      />
      <div className="actions">
        {back}
        <Button type="submit" look="dark">
          {runs.call.start}
        </Button>
      </div>
    </Form>
  );
}
