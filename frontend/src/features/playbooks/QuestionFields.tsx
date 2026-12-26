import { problemOf } from "../../api/fieldNames.ts";
import { Button } from "../../components/Button.tsx";
import { SelectField, TextArea, TextField } from "../../components/Field.tsx";
import { Section } from "../../components/Section.tsx";
import { humanise } from "../../format.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { withNewQuestion, type QuestionDraft } from "./draft.ts";
import type { DraftPartProps } from "./DraftForm.tsx";
import { LimitFields } from "./LimitFields.tsx";

const { playbooks } = strings;
const MAX_QUESTIONS = 20;

export function QuestionFields({ draft, onChange, problems }: DraftPartProps) {
  const { questions, actions } = draft;
  return (
    <Section title={playbooks.questions}>
      <ol className="rows">
        {questions.map((question, index) => (
          <li key={question.id}>
            <QuestionEditor
              title={playbooks.question(index + 1)}
              question={question}
              problemOf={(field) => problemOf(problems, `fields.${index}.${field}`)}
              usedBy={actions.find(({ questionId }) => questionId === question.id)?.use}
              onChange={(part) =>
                onChange({
                  questions: questions.map((it) =>
                    it.id === question.id ? { ...it, ...part } : it,
                  ),
                })
              }
              onRemove={
                questions.length > 1
                  ? () => onChange({ questions: questions.filter(({ id }) => id !== question.id) })
                  : undefined
              }
            />
          </li>
        ))}
      </ol>
      {questions.length < MAX_QUESTIONS && (
        <div className="actions">
          <Button onClick={() => onChange({ questions: withNewQuestion(questions) })}>
            {playbooks.addQuestion}
          </Button>
        </div>
      )}
    </Section>
  );
}

interface QuestionEditorProps {
  title: string;
  question: QuestionDraft;
  problemOf: (field: string) => string | undefined;
  /** The action that takes this answer. It accepts one kind of answer only. */
  usedBy: string | undefined;
  onChange: (part: Partial<QuestionDraft>) => void;
  onRemove: (() => void) | undefined;
}

function QuestionEditor(props: QuestionEditorProps) {
  const { title, question, problemOf, usedBy, onChange, onRemove } = props;
  const { key, ask, type, required, limits } = question;
  return (
    <fieldset className="field-group">
      <legend>{title}</legend>
      <TextArea
        label={playbooks.ask}
        problem={problemOf("ask")}
        required
        maxLength={500}
        value={ask}
        onChange={(ask) => onChange({ ask })}
      />
      <div className="field-row">
        <TextField
          label={playbooks.key}
          problem={problemOf("key")}
          hint={playbooks.keyHint}
          title={playbooks.keyPattern}
          pattern="[a-z][a-z0-9_]{1,49}"
          autoCapitalize="none"
          spellCheck={false}
          required
          value={key}
          onChange={(key) => onChange({ key })}
        />
        <SelectField
          label={playbooks.type}
          hint={usedBy && playbooks.usedByAction(humanise(usedBy))}
          disabled={usedBy !== undefined}
          options={Object.entries(playbooks.types).map(([value, label]) => ({ value, label }))}
          value={type}
          onChange={(value) => onChange({ type: knownKey(playbooks.types, value) ?? type })}
        />
        <LimitFields
          type={type}
          limits={limits}
          problemOf={problemOf}
          onChange={(part) => onChange({ limits: { ...limits, ...part } })}
        />
      </div>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={required}
          onChange={(event) => onChange({ required: event.target.checked })}
        />
        {playbooks.required}
      </label>
      {onRemove && usedBy === undefined && (
        <div className="actions">
          <Button aria-label={`${playbooks.removeQuestion}: ${title}`} onClick={onRemove}>
            {playbooks.removeQuestion}
          </Button>
        </div>
      )}
    </fieldset>
  );
}
