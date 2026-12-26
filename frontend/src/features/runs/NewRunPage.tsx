import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { problemsOf } from "../../api/errors.ts";
import { problemOf } from "../../api/fieldNames.ts";
import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { Facts } from "../../components/Facts.tsx";
import { SelectField, TextArea } from "../../components/Field.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";
import { playbooksQuery } from "../playbooks/queries.ts";
import { audienceOf, type Filter, type Way } from "./audience.ts";
import { AudiencePicker } from "./AudiencePicker.tsx";
import { CallPlan } from "./CallPlan.tsx";
import {
  clearHandOver,
  hasMessageHandedOver,
  messageHandedOver,
  peopleHandedOver,
} from "./handOver.ts";
import { useCallPlan } from "./useCallPlan.ts";

const { runs } = strings;
const { plan } = runs;
const MAX_MESSAGE = 300;

export function NewRunPage() {
  const query = useQuery(playbooksQuery);
  return (
    <Page title={runs.callPeople} intro={plan.intro} back={{ href: "/runs", label: runs.title }}>
      <QueryView query={query}>
        {(playbooks) => {
          const usable = playbooks.filter(callsPeople);
          return usable.length > 0 ? <Plan playbooks={usable} /> : <NoPlaybooks />;
        }}
      </QueryView>
    </Page>
  );
}

type Playbook = Schemas["PlaybookSummary"];

function callsPeople({ published_version, spec }: Playbook): boolean {
  return published_version !== null && spec !== null && spec.direction !== "inbound";
}

function takesOrders({ spec }: Playbook): boolean {
  return spec?.fields.some(({ type }) => type === "line_items") ?? false;
}

function NoPlaybooks() {
  return (
    <>
      <EmptyState text={plan.noPlaybooks} />
      <div className="actions">
        <Link className="button dark" href="/playbooks">
          {plan.openPlaybooks}
        </Link>
      </div>
    </>
  );
}

function Plan({ playbooks }: { playbooks: readonly Playbook[] }) {
  // Coming back about a product means taking an order, not whichever playbook is first.
  const [playbookId, setPlaybookId] = useState(() =>
    hasMessageHandedOver() ? (playbooks.find(takesOrders)?.id ?? "") : "",
  );
  const [chosen, setChosen] = useState(peopleHandedOver);
  const [way, setWay] = useState<Way>("chosen");
  const [filter, setFilter] = useState<Filter>({ q: "", kind: null });
  useEffect(clearHandOver, []);
  const playbook = playbooks.find(({ id }) => id === playbookId) ?? playbooks[0];
  const [message, setMessage] = useState(() => messageHandedOver(playbook?.spec?.languages[0]));
  const audience = audienceOf(way, filter, chosen);
  const callPlan = useCallPlan(playbook?.id ?? "", audience, message);
  if (!playbook) return null;
  return (
    <>
      <Section title={plan.playbookStep}>
        <SelectField
          label={runs.playbook}
          options={playbooks.map(({ id, name }) => ({ value: id, label: name }))}
          value={playbook.id}
          onChange={setPlaybookId}
        />
        <Facts facts={{ [plan.goal]: playbook.spec?.goal ?? null }} />
      </Section>
      <Section title={plan.peopleStep}>
        <AudiencePicker
          way={way}
          onWay={setWay}
          filter={filter}
          onFilter={setFilter}
          chosen={chosen}
          onChosen={setChosen}
        />
      </Section>
      <Section title={plan.messageStep}>
        <TextArea
          label={plan.message}
          hint={`${plan.messageHint} ${plan.messageLeft(MAX_MESSAGE - message.length)}.`}
          problem={problemOf(problemsOf(callPlan.query.error), "message")}
          value={message}
          maxLength={MAX_MESSAGE}
          // It is spoken as one line.
          onChange={(text) => setMessage(text.replace(/\s*\n\s*/g, " "))}
        />
      </Section>
      <Section title={plan.reviewStep}>
        {audience ? <CallPlan state={callPlan} /> : <EmptyState text={plan.choosePeople} />}
      </Section>
    </>
  );
}
