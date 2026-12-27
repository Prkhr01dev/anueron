import { useState, type SyntheticEvent } from "react";
import { problemOf } from "../../api/fieldNames.ts";
import { Button } from "../../components/Button.tsx";
import { SelectField, TextArea, TextField } from "../../components/Field.tsx";
import { Icon } from "../../components/Icon.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { Accordion, AccordionItem } from "../../components/ui/Accordion.tsx";
import { Switch } from "../../components/ui/Switch.tsx";
import { humanise } from "../../format.ts";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { withNewQuestion, type QuestionDraft } from "./draft.ts";
import type { DraftPartProps } from "./DraftForm.tsx";
import { FormPart } from "./FormPart.tsx";
import { LimitFields } from "./LimitFields.tsx";
import { ANSWER_ICONS } from "./looks.ts";
import { QUESTIONS_ID } from "./parts.ts";

const { playbooks } = strings;
const MAX_QUESTIONS = 20;
/** As long as a question takes to unfold. */
const UNFOLD_MS = 220;

/** One line for each question. It opens to be changed, or when something in it was refused. */
export function QuestionFields({ draft, onChange, problems }: DraftPartProps) {
  const { questions, actions } = draft;
  const [open, setOpen] = useState<number[]>([]);
  const show = (ids: readonly number[]) => setOpen((before) => [...new Set([...before, ...ids])]);
  const refused = questions
    .filter((_, index) =>
      [...problems.keys()].some((field) => field.startsWith(`fields.${index}.`)),
    )
    .map(({ id }) => id);
  const [refusedBefore, setRefusedBefore] = useState("");
  if (refused.join() !== refusedBefore) {
    setRefusedBefore(refused.join());
    show(refused);
  }

  /** The browser cannot show what is wrong with a field that is folded away. */
  function reveal(event: SyntheticEvent, id: number) {
    if (open.includes(id)) return;
    event.preventDefault();
    show([id]);
    const field = event.target as HTMLInputElement;
    // Only the first field that is refused takes the focus.
    const first = field.form?.querySelector(":is(input, select, textarea):invalid");
    if (field === first) setTimeout(() => field.reportValidity(), UNFOLD_MS);
  }

  return (
    <FormPart
      id={QUESTIONS_ID}
      title={playbooks.questions}
      hint={playbooks.questionsHint}
      className="gap-3"
    >
      <Accordion multiple value={open} onValueChange={(ids) => setOpen(ids as number[])}>
        {questions.map((question, index) => (
          <div key={question.id} onInvalidCapture={(event) => reveal(event, question.id)}>
            <AccordionItem
              value={question.id}
              summary={<Summary number={index + 1} question={question} />}
            >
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
                    ? () =>
                        onChange({ questions: questions.filter(({ id }) => id !== question.id) })
                    : undefined
                }
              />
            </AccordionItem>
          </div>
        ))}
      </Accordion>
      {questions.length < MAX_QUESTIONS && (
        <Button
          onClick={() => {
            const more = withNewQuestion(questions);
            onChange({ questions: more });
            show(more.slice(-1).map(({ id }) => id));
          }}
        >
          {playbooks.addQuestion}
        </Button>
      )}
    </FormPart>
  );
}

function Summary({ number, question }: { number: number; question: QuestionDraft }) {
  const { ask, type, required } = question;
  return (
    <>
      <span className="w-4 shrink-0 text-faint">{number}</span>
      <span className="grid min-w-0 flex-1 gap-0.5">
        <span className="truncate font-medium">
          {ask ? <PlainText text={ask} /> : playbooks.noText}
        </span>
        <span className="flex items-center gap-1.5 text-[0.8125rem] text-muted-foreground">
          <Icon name={ANSWER_ICONS[type]} look="small" />
          {playbooks.types[type]}
          {required && ` · ${playbooks.required}`}
        </span>
      </span>
    </>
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
    <fieldset className="grid gap-4">
      <legend className="visually-hidden">{title}</legend>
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
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Switch
          label={playbooks.required}
          checked={required}
          onChange={(required) => onChange({ required })}
        />
        {onRemove && usedBy === undefined && (
          <Button
            look="bare"
            aria-label={`${playbooks.removeQuestion}: ${title}`}
            onClick={onRemove}
          >
            {playbooks.removeQuestion}
          </Button>
        )}
      </div>
    </fieldset>
  );
}
