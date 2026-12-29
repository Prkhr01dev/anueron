import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { moveFocus } from "../../app/announce.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { useIsPhone } from "../../app/useIsPhone.ts";
import { Button } from "../../components/Button.tsx";
import { Bones } from "../../components/Bones.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { SelectField } from "../../components/Field.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Frame, FrameHeader, FramePanel, FrameTitle } from "../../components/ui/Frame.tsx";
import { RadioCards } from "../../components/ui/RadioCards.tsx";
import { strings } from "../../strings/index.ts";
import type { Question } from "../playbooks/draft.ts";
import { ANSWER_ICONS, DIRECTION_ICONS } from "../playbooks/looks.ts";
import { planQuery } from "../plan/queries.ts";
import { planStateOf } from "../plan/state.ts";
import { playbookQuery, playbooksQuery } from "../playbooks/queries.ts";
import { CallNotes } from "./CallNotes.tsx";
import { CallStage } from "./CallStage.tsx";
import { notesBefore } from "./notesBefore.ts";
import { browserCallsQuery } from "./queries.ts";
import { SETUP_ID } from "./useTestCall.ts";

const { calls, plan: planWords, playbooks: words } = strings;
const { test } = calls;

interface SetupProps {
  /** Why the server refused the last attempt. */
  error: Error | null;
  onStart: (chosen: Schemas["NewBrowserCall"]) => void;
}

export function TestCallSetup({ error, onStart }: SetupProps) {
  const query = useQuery(playbooksQuery);
  // In the address, so that a link can choose it.
  const [linked, setChosen] = useSearchParam("playbook");
  const isPhone = useIsPhone();
  const [isChanging, setIsChanging] = useState(false);
  return (
    <QueryView query={query}>
      {(playbooks) => {
        const chosen = playbooks.find(({ id }) => id === linked) ?? playbooks[0];
        if (!chosen) {
          return (
            <EmptyState icon="playbooks" title={words.empty} text={test.noPlaybooks}>
              <Link className="button dark" href="/playbooks">
                {strings.runs.plan.openPlaybooks}
              </Link>
            </EmptyState>
          );
        }
        const { id } = chosen;
        // On a phone the list would push the button that starts the call out of sight.
        const isFolded = isPhone && !isChanging;
        return (
          <div className="grid items-start gap-5 lg:grid-cols-[22rem_minmax(0,1fr)]">
            <Frame>
              <FrameHeader className={isFolded ? "border-b-0" : undefined}>
                <FrameTitle id={SETUP_ID} tabIndex={-1}>
                  {isFolded ? <PlainText text={chosen.name} /> : test.choose}
                </FrameTitle>
                {isFolded && playbooks.length > 1 && (
                  <Button
                    size="small"
                    onClick={() => {
                      setIsChanging(true);
                      moveFocus(SETUP_ID);
                    }}
                  >
                    {test.change}
                  </Button>
                )}
              </FrameHeader>
              {!isFolded && (
                <FramePanel className="grid max-h-[32rem] gap-3 overflow-y-auto p-3 max-sm:max-h-none max-sm:p-3">
                  <RadioCards
                    label={test.playbook}
                    isLabelHidden
                    options={playbooks.map(({ id, name, spec }) => ({
                      value: id,
                      label: name,
                      ...(spec && {
                        // On a phone the way to the button is what counts.
                        text: (
                          <span className="max-sm:hidden">{words.directions[spec.direction]}</span>
                        ),
                        icon: DIRECTION_ICONS[spec.direction],
                      }),
                    }))}
                    value={id}
                    onChange={setChosen}
                  />
                  {isPhone && (
                    <Button
                      onClick={() => {
                        setIsChanging(false);
                        moveFocus(SETUP_ID);
                      }}
                    >
                      {test.chosen}
                    </Button>
                  )}
                </FramePanel>
              )}
            </Frame>
            <Ready key={id} playbookId={id} error={error} onStart={onStart} />
          </div>
        );
      }}
    </QueryView>
  );
}

/** Everything about the call that comes next, and the button that starts it. */
function Ready({ playbookId, error, onStart }: SetupProps & { playbookId: string }) {
  const query = useQuery(playbookQuery(playbookId));
  const { data: browserCalls } = useQuery(browserCallsQuery);
  const { data: plan, error: planError } = useQuery(planQuery);
  const planState = planStateOf({ data: plan, error: planError });
  const [chosen, setChosen] = useState("");
  if (planState === "loading") return <Bones />;
  return (
    <QueryView query={query}>
      {({ name, versions }) => {
        const version =
          versions.find((each) => String(each.version) === chosen) ??
          versions.find((each) => each.published_at) ??
          versions[0];
        if (!version) return null;
        const { spec, spoken_opening } = version;
        return (
          <div className="grid min-w-0 gap-5">
            <CallStage
              look="waiting"
              head={
                <h2 className="font-sans text-base font-semibold tracking-normal">
                  <PlainText text={name} />
                </h2>
              }
            >
              <div className="grid max-w-xl gap-2 max-sm:order-last">
                <p className="text-sm text-night-soft">{test.opening}</p>
                <blockquote
                  lang={spec.languages[0]}
                  className="text-xl leading-relaxed wrap-anywhere max-sm:text-lg"
                >
                  {spoken_opening}
                </blockquote>
              </div>
              <Start
                plan={plan}
                whyNot={browserCalls?.why_not}
                onStart={() => onStart({ playbook_id: playbookId, version: version.version })}
              />
            </CallStage>
            <ErrorNotice error={error} />
            <div className="grid items-start gap-5 sm:grid-cols-2">
              <Frame>
                <FrameHeader>
                  <FrameTitle>{test.willAsk}</FrameTitle>
                </FrameHeader>
                <FramePanel>
                  <WillAsk questions={spec.fields} />
                </FramePanel>
              </Frame>
              <Frame>
                <FrameHeader>
                  <FrameTitle>{test.before}</FrameTitle>
                </FrameHeader>
                <FramePanel className="grid gap-5">
                  <CallNotes
                    notes={[
                      ...notesBefore(planState),
                      { icon: "approvals", text: test.afterwards },
                    ]}
                  />
                  {versions.length > 1 && (
                    <SelectField
                      label={test.version}
                      options={versions.map((each) => ({
                        value: String(each.version),
                        label: test.versionName(each.version, each.published_at !== null),
                      }))}
                      value={String(version.version)}
                      onChange={setChosen}
                    />
                  )}
                </FramePanel>
              </Frame>
            </div>
          </div>
        );
      }}
    </QueryView>
  );
}

interface StartProps {
  /** Not there when it could not be loaded. The server then decides at the start. */
  plan: Schemas["PlanDetail"] | undefined;
  /** What keeps every call here from starting. */
  whyNot: string | null | undefined;
  onStart: () => void;
}

function Start({ plan, whyNot, onStart }: StartProps) {
  if (whyNot) return <Reason text={whyNot} />;
  if (plan?.free_calls_left === 0) {
    return (
      <>
        <Reason text={planWords.callUsed} />
        <Link className="button stage-start" href="/plan">
          {planWords.seePlans}
        </Link>
      </>
    );
  }
  return (
    <>
      {plan?.kind === "free" && (
        <div className="grid gap-1">
          <p className="font-semibold">
            {planWords.callsLeft(plan.free_calls_left ?? 0, plan.call_minutes)}
          </p>
          <p className="text-sm text-night-soft">{planWords.whenUsed}</p>
        </div>
      )}
      <Button className="button stage-start" onClick={onStart}>
        <Icon name="mic" />
        {test.start}
      </Button>
      <p className="text-sm text-night-soft">{test.microphone}</p>
    </>
  );
}

function Reason({ text }: { text: string }) {
  return (
    <p className="flex max-w-md items-start gap-2.5 rounded-xl bg-night-raised px-4 py-3 text-left">
      <Icon name="info" />
      {text}
    </p>
  );
}

function WillAsk({ questions }: { questions: readonly Question[] }) {
  return (
    <ol className="grid gap-3">
      {questions.map(({ key, ask, type }) => (
        <li key={key} className="flex items-start gap-3">
          <span className="mt-px text-faint">
            <Icon name={ANSWER_ICONS[type]} />
          </span>
          <span className="min-w-0 wrap-anywhere">
            <PlainText text={ask} />
          </span>
        </li>
      ))}
    </ol>
  );
}
