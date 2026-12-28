import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { moveFocus } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { SelectField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { SavedNote } from "../../components/SavedNote.tsx";
import { strings } from "../../strings/index.ts";
import { playbooksQuery } from "../playbooks/queries.ts";
import { answering, setPlaybook } from "./phoneLines.ts";

type Line = Schemas["PhoneLineDetail"];

const { answers } = strings.team;

/** Which playbook answers this number, and the way to choose another one. */
export function LinePlaybook({ line }: { line: Line }) {
  const [isChoosing, setIsChoosing] = useState(false);
  const [result, setResult] = useState("");
  const headId = `line-playbook-${line.id}`;
  function close(): void {
    setIsChoosing(false);
    moveFocus(headId);
  }
  return (
    <>
      <div className="setting">
        <p id={headId} tabIndex={-1} className="wrap-anywhere">
          {answers.by}{" "}
          <Link className="font-semibold" href={href("/playbooks/:id", { id: line.playbook_id })}>
            <PlainText text={line.playbook} />
          </Link>
        </p>
        {!isChoosing && (
          <Button
            onClick={() => {
              setResult("");
              setIsChoosing(true);
            }}
          >
            {answers.change}
          </Button>
        )}
      </div>
      {isChoosing && (
        <Choice
          line={line}
          onSaved={(name) => {
            setResult(answers.saved(name));
            close();
          }}
          onCancel={close}
        />
      )}
      <SavedNote text={result} />
    </>
  );
}

interface ChoiceProps {
  line: Line;
  onSaved: (name: string) => void;
  onCancel: () => void;
}

function Choice({ line, onSaved, onCancel }: ChoiceProps) {
  const query = useQuery(playbooksQuery);
  return (
    <QueryView query={query}>
      {(all) => {
        const fitting = answering(all);
        return fitting.length === 0 ? (
          <div className="actions">
            <p>
              {answers.none} <Link href="/playbooks">{strings.team.profile.openPlaybooks}</Link>
            </p>
            <Button look="bare" onClick={onCancel}>
              {strings.common.cancel}
            </Button>
          </div>
        ) : (
          <ChoiceForm line={line} fitting={fitting} onSaved={onSaved} onCancel={onCancel} />
        );
      }}
    </QueryView>
  );
}

interface ChoiceFormProps extends ChoiceProps {
  fitting: readonly Schemas["PlaybookSummary"][];
}

function ChoiceForm({ line, fitting, onSaved, onCancel }: ChoiceFormProps) {
  const [chosen, setChosen] = useState(line.playbook_id);
  const client = useQueryClient();
  const save = useSubmit({
    send: () => setPlaybook(client, line.id, chosen),
    onSuccess: () => onSaved(fitting.find(({ id }) => id === chosen)?.name ?? ""),
  });
  const isKnown = fitting.some(({ id }) => id === chosen);
  return (
    <Form error={save.error} onSubmit={() => save.submit()}>
      <SelectField
        // The button that opened this has gone.
        autoFocus
        label={answers.field}
        hint={isKnown && fitting.length === 1 ? answers.only : answers.hint}
        required
        value={isKnown ? chosen : ""}
        options={[
          ...(isKnown ? [] : [{ value: "", label: answers.choose }]),
          ...fitting.map(({ id, name }) => ({ value: id, label: name })),
        ]}
        onChange={setChosen}
      />
      <div className="actions">
        <Button
          type="submit"
          look="dark"
          isBusy={save.isBusy}
          disabled={!isKnown || chosen === line.playbook_id}
        >
          {answers.save}
        </Button>
        <Button look="bare" isBusy={save.isBusy} onClick={onCancel}>
          {strings.common.cancel}
        </Button>
      </div>
    </Form>
  );
}
