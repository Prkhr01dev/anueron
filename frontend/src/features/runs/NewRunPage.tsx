import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useState, type ReactNode } from "react";
import { problemsOf } from "../../api/errors.ts";
import { problemOf } from "../../api/fieldNames.ts";
import type { Schemas } from "../../api/client.ts";
import { changeSearchParams, Link, useSearchParam } from "../../app/router.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { TextArea } from "../../components/Field.tsx";
import { Page } from "../../components/Page.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { StepMark } from "../../components/Steps.tsx";
import { Frame, FrameHeader, FramePanel, FrameTitle } from "../../components/ui/Frame.tsx";
import { RadioCards } from "../../components/ui/RadioCards.tsx";
import { knownKey } from "../../keys.ts";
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
    <EmptyState icon="run" title={plan.noPlaybooks} text={plan.noPlaybooksHint}>
      <Link className="button dark" href="/playbooks">
        {plan.openPlaybooks}
      </Link>
    </EmptyState>
  );
}

function Plan({ playbooks }: { playbooks: readonly Playbook[] }) {
  // Coming back about a product means taking an order, not whichever playbook is first.
  const [suggestedId] = useState(() =>
    hasMessageHandedOver() ? (playbooks.find(takesOrders)?.id ?? "") : "",
  );
  // In the address, so that a reload or a way back keeps them. Who was chosen by name is not.
  const [linkedId, setPlaybookId] = useSearchParam("playbook");
  const [linkedWay, setWay] = useSearchParam("who");
  const [q] = useSearchParam("q");
  const [kind] = useSearchParam("kind");
  const playbookId = linkedId || suggestedId;
  const way: Way = knownKey(plan.ways, linkedWay) ?? "chosen";
  const filter: Filter = { q, kind: knownKey(strings.contacts.kinds, kind) };
  const [chosen, setChosen] = useState(peopleHandedOver);
  useEffect(clearHandOver, []);
  const playbook = playbooks.find(({ id }) => id === playbookId) ?? playbooks[0];
  const [message, setMessage] = useState(() => messageHandedOver(playbook?.spec?.languages[0]));
  const audience = audienceOf(way, filter, chosen);
  const callPlan = useCallPlan(playbook?.id ?? "", audience, message);
  if (!playbook) return null;
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_23rem]">
      <div className="grid min-w-0 gap-5">
        <PlanStep number={1} title={plan.playbookStep} isDone>
          <RadioCards
            label={runs.playbook}
            isLabelHidden
            className="sm:grid-cols-2"
            options={playbooks.map(({ id, name, spec }) => ({
              value: id,
              label: name,
              text: spec && (
                <span className="line-clamp-3">
                  <PlainText text={spec.goal} />
                </span>
              ),
            }))}
            value={playbook.id}
            onChange={setPlaybookId}
          />
        </PlanStep>
        <PlanStep number={2} title={plan.peopleStep} isDone={audience !== null}>
          <AudiencePicker
            way={way}
            onWay={setWay}
            filter={filter}
            onFilter={({ q, kind }) => changeSearchParams({ q, kind: kind ?? "" })}
            chosen={chosen}
            onChosen={setChosen}
          />
        </PlanStep>
        <PlanStep number={3} title={plan.messageStep} isDone={message.trim() !== ""}>
          <TextArea
            label={plan.message}
            hint={plan.messageHint}
            problem={problemOf(problemsOf(callPlan.query.error), "message")}
            value={message}
            maxLength={MAX_MESSAGE}
            // It is spoken as one line.
            onChange={(text) => setMessage(text.replace(/\s*\n\s*/g, " "))}
          />
          <p className="text-[0.8125rem] text-muted-foreground">
            {plan.messageLeft(MAX_MESSAGE - message.length)}
          </p>
        </PlanStep>
      </div>
      <Frame aria-label={plan.reviewStep} className="lg:sticky lg:top-[calc(var(--bar)+1.25rem)]">
        <FrameHeader>
          <FrameTitle className="flex items-center gap-2.5">
            <StepMark number={4} isCurrent={audience !== null} />
            {plan.reviewStep}
          </FrameTitle>
          {audience && !callPlan.isCurrent && (
            <span className="text-[0.8125rem] text-muted-foreground" role="status">
              {runs.review.updating}
            </span>
          )}
        </FrameHeader>
        <FramePanel className="overflow-y-auto lg:max-h-[calc(100dvh-10rem)]">
          {audience ? (
            <CallPlan state={callPlan} language={playbook.spec?.languages[0]} />
          ) : (
            <p className="py-6 text-center text-balance text-muted-foreground">
              {plan.choosePeople}
            </p>
          )}
        </FramePanel>
      </Frame>
    </div>
  );
}

interface PlanStepProps {
  number: number;
  title: string;
  isDone: boolean;
  children: ReactNode;
}

function PlanStep({ number, title, isDone, children }: PlanStepProps) {
  const id = useId();
  return (
    <Frame aria-labelledby={id}>
      <FrameHeader>
        <FrameTitle id={id} className="flex items-center gap-2.5">
          <StepMark number={number} isDone={isDone} />
          {title}
        </FrameTitle>
      </FrameHeader>
      <FramePanel className="grid gap-4">{children}</FramePanel>
    </Frame>
  );
}
