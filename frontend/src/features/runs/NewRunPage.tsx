import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useState, type ReactNode } from "react";
import { problemsOf } from "../../api/errors.ts";
import { problemOf } from "../../api/fieldNames.ts";
import type { Schemas } from "../../api/client.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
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
  messageHandedOver,
  peopleHandedOver,
  type SpokenMessage,
} from "./handOver.ts";
import { startingPlaybook } from "./startingPlaybook.ts";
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

/** In the language that the playbook opens in, or empty. */
function wordsFor(playbook: Playbook | undefined, message: SpokenMessage | null): string {
  const language = playbook?.spec?.languages[0];
  return (language && message?.[language]) ?? "";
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
  const [handedOver] = useState(messageHandedOver);
  // Coming back about a product means taking an order.
  const [suggestedId] = useState(handedOver ? (playbooks.find(takesOrders)?.id ?? "") : "");
  // In the address, so that a reload or a way back keeps them.
  const [linkedId, setPlaybookId] = useSearchParam("playbook");
  const [linkedWay, setWay] = useSearchParam("who");
  const way: Way = knownKey(plan.ways, linkedWay) ?? "chosen";
  // Not in the address: it can hold a person's name. The kind is not either, because a way back
  // that kept it without the words would plan calls to more people than were chosen.
  const [filter, setFilter] = useState<Filter>({ q: "", kind: null });
  const [chosen, setChosen] = useState(peopleHandedOver);
  useEffect(clearHandOver, []);
  const playbook = startingPlaybook(playbooks, linkedId || suggestedId);
  const [message, setMessage] = useState(() => wordsFor(playbook, handedOver));
  const audience = audienceOf(way, filter, chosen);
  const callPlan = useCallPlan(playbook?.id ?? null, audience, message);
  const isReady = playbook !== undefined && audience !== null;
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_23rem]">
      <div className="grid min-w-0 gap-5">
        <PlanStep number={1} title={plan.playbookStep} isDone={playbook !== undefined}>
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
            value={playbook?.id ?? null}
            onChange={(id) => {
              setPlaybookId(id);
              const chosen = playbooks.find((each) => each.id === id);
              if (!playbook && !message) setMessage(wordsFor(chosen, handedOver));
            }}
          />
        </PlanStep>
        <PlanStep number={2} title={plan.peopleStep} isDone={audience !== null}>
          <AudiencePicker
            way={way}
            onWay={setWay}
            filter={filter}
            onFilter={setFilter}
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
          <p className="text-sm text-muted-foreground">
            {plan.messageLeft(MAX_MESSAGE - message.length)}
          </p>
        </PlanStep>
      </div>
      <Frame aria-label={plan.reviewStep} className="lg:sticky lg:top-[calc(var(--bar)+1.25rem)]">
        <FrameHeader>
          <FrameTitle className="flex items-center gap-2.5">
            <StepMark number={4} isCurrent={isReady} />
            {plan.reviewStep}
          </FrameTitle>
          {isReady && !callPlan.isCurrent && (
            <span className="text-sm text-muted-foreground" role="status">
              {runs.review.updating}
            </span>
          )}
        </FrameHeader>
        <FramePanel className="overflow-y-auto lg:max-h-[calc(100dvh-10rem)]">
          {isReady ? (
            <CallPlan state={callPlan} language={playbook.spec?.languages[0]} />
          ) : (
            <p className="py-6 text-center text-balance text-muted-foreground">
              {playbook ? plan.choosePeople : plan.choosePlaybook}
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
