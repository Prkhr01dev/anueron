import { Facts } from "../../components/Facts.tsx";
import { Section } from "../../components/Section.tsx";
import { Tag } from "../../components/Tag.tsx";
import { humanise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import type { Question, Spec } from "./draft.ts";
import { eventName } from "./eventName.ts";

const { playbooks } = strings;

/** A playbook in plain words. */
export function SpecView({ spec, spokenOpening }: { spec: Spec; spokenOpening: string }) {
  const { fields, actions = [], notify = [] } = spec;
  return (
    <div className="two-columns">
      <div className="column">
        <Section title={playbooks.about}>
          <p className="playbook-goal">{spec.goal}</p>
          <Facts
            facts={{
              [playbooks.businessName]: spec.business_name,
              [playbooks.direction]: playbooks.directions[spec.direction],
              [playbooks.spokenLanguages]: spec.languages
                .map((language) => playbooks.languages[language])
                .join(", "),
            }}
          />
          <h3>{playbooks.opening}</h3>
          <blockquote className="opening-words" lang={spec.languages[0]}>
            {spokenOpening}
          </blockquote>
          <p className="muted">{playbooks.openingNote}</p>
          <h3>{playbooks.handOver}</h3>
          <ul className="bullets">
            {spec.hand_over_when.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </Section>
      </div>
      <div className="column">
        <Section title={playbooks.questions}>
          <ol className="rows numbered">
            {fields.map((question) => (
              <li key={question.key}>
                <QuestionRow question={question} />
              </li>
            ))}
          </ol>
        </Section>
        <Section title={playbooks.actions}>
          {actions.length === 0 && <p>{playbooks.noActions}</p>}
          <ul className="rows">
            {actions.map(({ use, from, approve }) => (
              <li key={use}>
                <h3>{humanise(use)}</h3>
                <Facts
                  facts={{
                    [playbooks.basedOn]: fields.find(({ key }) => key === from)?.ask ?? from,
                    [playbooks.approvedBy]: playbooks.approvers[approve],
                  }}
                />
              </li>
            ))}
          </ul>
        </Section>
        <Section title={playbooks.messages}>
          {notify.length === 0 && <p>{playbooks.noMessages}</p>}
          <ul className="rows">
            {notify.map(({ on, to, template }, index) => (
              <li key={index}>
                <h3>{eventName(on)}</h3>
                <Facts
                  facts={{
                    [playbooks.sentTo]: to.map((who) => playbooks.recipients[who]).join(", "),
                    [playbooks.template]: humanise(template),
                  }}
                />
              </li>
            ))}
          </ul>
        </Section>
      </div>
    </div>
  );
}

function QuestionRow({ question }: { question: Question }) {
  return (
    <div className="split">
      <span className="list-main">
        <strong>{question.ask}</strong>
        <span className="muted small">
          {playbooks.types[question.type]}: {playbooks.limits(question)}
        </span>
      </span>
      {question.required && <Tag icon="check" text={playbooks.required} />}
    </div>
  );
}
