import { useQueryClient } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { Button } from "../../components/Button.tsx";
import { Form } from "../../components/Form.tsx";
import { Page } from "../../components/Page.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";
import { CallNotes } from "../calls/CallNotes.tsx";
import { LiveCall } from "../calls/LiveCall.tsx";
import { SETUP_ID, useTestCall } from "../calls/useTestCall.ts";
import { describe } from "../contacts/describe.ts";
import { RUNS_KEY } from "./queries.ts";

const { calls, runs } = strings;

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
          another={runs.call.back}
          onAnother={close}
        />
      ) : (
        <Section title={calls.test.before} headingId={SETUP_ID}>
          <Form
            error={error}
            onSubmit={() =>
              void start({
                playbook_id: run.playbook_id,
                version: run.playbook_version,
                run_person: { run_id: run.id, contact_id: person.id },
              })
            }
          >
            <CallNotes
              notes={[
                { icon: "mic", text: calls.test.microphone },
                { icon: "info", text: calls.test.cost },
                { icon: "hang_up", text: calls.test.leaving },
                { icon: "history", text: runs.call.counts },
              ]}
            />
            <div className="actions">
              <Button onClick={close}>{runs.call.back}</Button>
              <Button type="submit" look="dark">
                {runs.call.start}
              </Button>
            </div>
          </Form>
        </Section>
      )}
    </Page>
  );
}
