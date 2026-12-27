import { useId, type ReactNode } from "react";
import { Icon, type IconName } from "../../components/Icon.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { Badge } from "../../components/ui/Badge.tsx";
import { Frame, FrameHeader, FramePanel, FrameTitle } from "../../components/ui/Frame.tsx";
import { humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import type { Question, Spec } from "./draft.ts";
import { eventName } from "./eventName.ts";
import { ANSWER_ICONS } from "./looks.ts";
import { OpeningWords } from "./OpeningWords.tsx";

const { playbooks } = strings;

/** A playbook as the call it makes: what is said, what is asked and what comes of it. */
export function SpecView({ spec, spokenOpening }: { spec: Spec; spokenOpening: string }) {
  const { fields, actions = [], notify = [] } = spec;
  return (
    <Frame aria-label={playbooks.howItGoes}>
      <FrameHeader>
        <FrameTitle>{playbooks.howItGoes}</FrameTitle>
      </FrameHeader>
      <FramePanel>
        <ol>
          <Part icon="message" title={playbooks.saysFirst}>
            <OpeningWords spec={spec} spoken={spokenOpening} />
            <p className="mt-2 flex items-start gap-2 text-[0.8125rem] text-muted-foreground">
              <span className="mt-0.5">
                <Icon name="lock" look="small" />
              </span>
              {playbooks.openingNote}
            </p>
          </Part>
          <Part icon="mic" title={playbooks.thenAsks}>
            <ol className="grid gap-px overflow-clip rounded-xl border bg-border">
              {fields.map((question, index) => (
                <QuestionRow key={question.key} number={index + 1} question={question} />
              ))}
            </ol>
          </Part>
          <Part icon="approvals" title={playbooks.thenProposes} isLast={notify.length === 0}>
            {actions.length === 0 && <p>{playbooks.noActions}</p>}
            <ul className="grid gap-2">
              {actions.map(({ use, from, approve }) => (
                <li key={use} className="grid gap-1 rounded-xl border px-4 py-3">
                  <h3>{humanise(use)}</h3>
                  <p className="text-muted-foreground">
                    {playbooks.basedOn}{" "}
                    <PlainText text={fields.find(({ key }) => key === from)?.ask ?? from} />
                  </p>
                  <p className="flex items-center gap-2 text-info-foreground">
                    <Icon name="contacts" look="small" />
                    {playbooks.decides[approve]}
                  </p>
                </li>
              ))}
            </ul>
          </Part>
          {notify.length > 0 && (
            <Part icon="send" title={playbooks.thenTells} isLast>
              <ul className="grid gap-2">
                {notify.map(({ on, to, template }, index) => (
                  <li
                    key={index}
                    className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border px-4 py-3"
                  >
                    <span className="min-w-0 flex-1 basis-48">
                      <strong className="block font-semibold">{eventName(on)}</strong>
                      <span className="text-[0.8125rem] text-muted-foreground">
                        {playbooks.template}: {humanise(template)}
                      </span>
                    </span>
                    <span className="flex flex-wrap gap-1.5">
                      {to.map((who) => (
                        <Badge key={who} variant="muted">
                          {playbooks.recipients[who]}
                        </Badge>
                      ))}
                    </span>
                  </li>
                ))}
              </ul>
            </Part>
          )}
        </ol>
      </FramePanel>
    </Frame>
  );
}

interface PartProps {
  icon: IconName;
  title: string;
  /** The line to the next part ends here. */
  isLast?: boolean;
  children: ReactNode;
}

function Part({ icon, title, isLast = false, children }: PartProps) {
  const id = useId();
  return (
    <li
      aria-labelledby={id}
      className="relative grid grid-cols-[2rem_minmax(0,1fr)] gap-x-3.5 pb-8 last:pb-0 max-sm:gap-x-2.5"
    >
      {!isLast && (
        <span aria-hidden="true" className="absolute top-9 bottom-1 left-4 w-px bg-edge" />
      )}
      <span className="inline-flex size-8 items-center justify-center rounded-full border bg-background text-info-foreground [&_svg]:size-4">
        <Icon name={icon} />
      </span>
      <div className="min-w-0">
        <h3 id={id} className="mb-2.5 pt-1.5">
          {title}
        </h3>
        {children}
      </div>
    </li>
  );
}

function QuestionRow({ number, question }: { number: number; question: Question }) {
  const { ask, type, required } = question;
  return (
    <li className="flex gap-3 bg-background px-4 py-3">
      <span className="w-4 shrink-0 text-faint" aria-hidden="true">
        {number}
      </span>
      <div className="grid min-w-0 flex-1 gap-1">
        <span className="font-medium wrap-anywhere">
          <PlainText text={ask} />
        </span>
        <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[0.8125rem] text-muted-foreground">
          <span className="inline-flex items-center gap-1.5 font-medium">
            <Icon name={ANSWER_ICONS[type]} look="small" />
            {playbooks.types[type]}
          </span>
          <span className="wrap-anywhere">{playbooks.limits(question)}</span>
        </span>
      </div>
      {required && (
        <Badge variant="info" className="self-start whitespace-nowrap">
          {playbooks.required}
        </Badge>
      )}
    </li>
  );
}
