import { SelectField } from "../../components/Field.tsx";
import { humanise } from "../../format.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { CheckboxGroup } from "./CheckboxGroup.tsx";
import type { ActionDraft, QuestionDraft } from "./draft.ts";
import type { DraftPartProps } from "./DraftForm.tsx";
import { eventName } from "./eventName.ts";
import { FormPart } from "./FormPart.tsx";
import { ACTIONS_ID } from "./parts.ts";

const { playbooks } = strings;

/** The API does not list the actions there are, so those already here can only be adjusted. */
export function ActionFields({ draft, onChange }: Omit<DraftPartProps, "problems">) {
  const { actions, notify, questions } = draft;
  return (
    <FormPart id={ACTIONS_ID} title={playbooks.actions} hint={playbooks.actionsFixed}>
      {actions.length === 0 && <p>{playbooks.noActions}</p>}
      {actions.map((action) => (
        <ActionEditor
          key={action.use}
          action={action}
          questions={questions}
          onChange={(part) =>
            onChange({
              actions: actions.map((it) => (it.use === action.use ? { ...it, ...part } : it)),
            })
          }
        />
      ))}
      {notify.length > 0 && <h3>{playbooks.messages}</h3>}
      {notify.map((rule, index) => (
        <CheckboxGroup
          key={index}
          label={eventName(rule.on)}
          names={playbooks.recipients}
          chosen={rule.to}
          onChange={(to) =>
            onChange({ notify: notify.map((it) => (it === rule ? { ...it, to } : it)) })
          }
        />
      ))}
    </FormPart>
  );
}

interface ActionEditorProps {
  action: ActionDraft;
  questions: QuestionDraft[];
  onChange: (part: Partial<ActionDraft>) => void;
}

function ActionEditor({ action, questions, onChange }: ActionEditorProps) {
  // An action accepts one kind of answer: the kind it already uses.
  const accepted = questions.find(({ id }) => id === action.questionId)?.type;
  return (
    <fieldset className="field-group">
      <legend>{humanise(action.use)}</legend>
      <div className="field-row">
        <SelectField
          label={playbooks.basedOn}
          options={questions
            .filter(({ type }) => type === accepted)
            .map(({ id, ask, key }) => ({ value: String(id), label: ask || key }))}
          value={String(action.questionId)}
          onChange={(id) => onChange({ questionId: Number(id) })}
        />
        <SelectField
          label={playbooks.approvedBy}
          options={Object.entries(playbooks.approvers).map(([value, label]) => ({ value, label }))}
          value={action.approve}
          onChange={(value) =>
            onChange({ approve: knownKey(playbooks.approvers, value) ?? action.approve })
          }
        />
      </div>
    </fieldset>
  );
}
