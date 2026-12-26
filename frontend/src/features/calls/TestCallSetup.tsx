import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { useSearchParam } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Facts } from "../../components/Facts.tsx";
import { SelectField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Notice } from "../../components/Notice.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";
import { playbookQuery, playbooksQuery } from "../playbooks/queries.ts";
import { browserCallsQuery } from "./queries.ts";
import { SETUP_ID } from "./useTestCall.ts";

const { test } = strings.calls;

interface SetupProps {
  /** Why the server refused the last attempt. */
  error: Error | null;
  onStart: (chosen: Schemas["NewBrowserCall"]) => void;
}

export function TestCallSetup({ error, onStart }: SetupProps) {
  const query = useQuery(playbooksQuery);
  // In the address, so that a link can choose it.
  const [linked, setChosen] = useSearchParam("playbook");
  return (
    <Section title={test.choose} headingId={SETUP_ID}>
      <QueryView query={query}>
        {(playbooks) => {
          const id = (playbooks.find(({ id }) => id === linked) ?? playbooks[0])?.id;
          if (!id) return <EmptyState text={test.noPlaybooks} />;
          return (
            <>
              <SelectField
                label={test.playbook}
                options={playbooks.map(({ id, name }) => ({ value: id, label: name }))}
                value={id}
                onChange={setChosen}
              />
              <VersionForm key={id} playbookId={id} error={error} onStart={onStart} />
            </>
          );
        }}
      </QueryView>
    </Section>
  );
}

function VersionForm({ playbookId, error, onStart }: SetupProps & { playbookId: string }) {
  const query = useQuery(playbookQuery(playbookId));
  const { data: browserCalls } = useQuery(browserCallsQuery);
  const [chosen, setChosen] = useState("");
  return (
    <QueryView query={query}>
      {({ versions }) => {
        const version =
          versions.find((each) => String(each.version) === chosen) ??
          versions.find((each) => each.published_at) ??
          versions[0];
        if (!version) return null;
        return (
          <Form
            error={error}
            onSubmit={() => onStart({ playbook_id: playbookId, version: version.version })}
          >
            <SelectField
              label={test.version}
              options={versions.map((each) => ({
                value: String(each.version),
                label: test.versionName(each.version, each.published_at !== null),
              }))}
              value={String(version.version)}
              onChange={setChosen}
            />
            <Facts
              facts={{ [test.goal]: version.spec.goal, [test.opening]: version.spoken_opening }}
            />
            {browserCalls?.why_not ? (
              <Notice>{browserCalls.why_not}</Notice>
            ) : (
              <Button type="submit" look="dark">
                {test.start}
              </Button>
            )}
          </Form>
        );
      }}
    </QueryView>
  );
}
