import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { announce, moveFocus } from "../../app/announce.ts";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Notice } from "../../components/Notice.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { SavedNote } from "../../components/SavedNote.tsx";
import { strings } from "../../strings/index.ts";
import { phoneLinesQuery, refusalOf, setManager } from "./phoneLines.ts";
import { SettingsPart } from "./SettingsPart.tsx";

type Line = Schemas["PhoneLineDetail"];

const { manager } = strings.team;

/** Whose phone rings when a caller asks for a person. Nothing for a business without a line. */
export function ManagerNumbers() {
  const isOwner = useUser().role === "owner";
  const { data, error, isFetching, refetch } = useQuery({ ...phoneLinesQuery, enabled: isOwner });
  if (!isOwner || (data ? data.length === 0 : !error)) return null;
  return (
    <SettingsPart title={manager.title} note={manager.note}>
      {error && (
        <div className="stack">
          <Notice tone="danger">{manager.notLoaded}</Notice>
          <Button isBusy={isFetching} onClick={() => void refetch()}>
            {strings.common.tryAgain}
          </Button>
        </div>
      )}
      {data && (
        <>
          <ul className="grid gap-5 divide-y">
            {data.map((line) => (
              <li key={line.id} className="grid gap-3 pb-5 last:pb-0">
                <LineManager line={line} />
              </li>
            ))}
          </ul>
          <GoodToKnow />
        </>
      )}
    </SettingsPart>
  );
}

function LineManager({ line }: { line: Line }) {
  const { id, phone_last4, manager_phone_last4: last4, playbook } = line;
  const [step, setStep] = useState<"shown" | "editing" | "removing">("shown");
  const [result, setResult] = useState("");
  const client = useQueryClient();
  const headId = `line-${id}`;
  function open(next: "editing" | "removing"): void {
    setResult("");
    setStep(next);
  }
  function close(): void {
    setStep("shown");
    moveFocus(headId);
  }
  return (
    <>
      <div>
        <h3 id={headId} tabIndex={-1} className="font-medium">
          {manager.line(phone_last4)}
        </h3>
        <p className="text-sm text-faint wrap-anywhere">
          <PlainText text={playbook} />
        </p>
      </div>
      <p>{last4 ? manager.rings(last4) : manager.none}</p>
      {step === "editing" && (
        <NumberForm
          lineId={id}
          onSaved={(saved) => {
            setResult(manager.saved(saved));
            close();
          }}
          onCancel={close}
        />
      )}
      <div className="actions">
        {step !== "editing" && (
          <>
            <Button onClick={() => open("editing")}>{last4 ? manager.change : manager.add}</Button>
            {last4 && <Button onClick={() => open("removing")}>{manager.remove}</Button>}
          </>
        )}
        <SavedNote text={result} />
      </div>
      {step === "removing" && (
        <ConfirmDialog
          title={manager.removeTitle}
          text={manager.removeText}
          confirm={manager.removeConfirm}
          isDestructive
          send={() => setManager(client, id, null)}
          onSuccess={() => {
            setResult(manager.removed);
            announce(manager.removed, headId);
          }}
          onClose={() => setStep("shown")}
        />
      )}
    </>
  );
}

interface NumberFormProps {
  lineId: string;
  /** With the last digits as the server has them. */
  onSaved: (last4: string | null) => void;
  onCancel: () => void;
}

/** The full number is only here, and is gone with the form. */
function NumberForm({ lineId, onSaved, onCancel }: NumberFormProps) {
  const [typed, setTyped] = useState("");
  const field = useRef<HTMLInputElement>(null);
  const client = useQueryClient();
  const save = useSubmit({
    send: () => setManager(client, lineId, typed.trim()),
    onSuccess: onSaved,
  });
  const refusal = refusalOf(save.error);
  useEffect(() => {
    if (save.error) field.current?.focus();
  }, [save.error]);
  return (
    <Form error={refusal ? null : save.error} onSubmit={() => save.submit()}>
      <TextField
        ref={field}
        // The button that opened this has gone.
        autoFocus
        label={manager.field}
        hint={manager.hint}
        problem={refusal ?? undefined}
        type="tel"
        inputMode="tel"
        autoComplete="off"
        maxLength={30}
        required
        value={typed}
        onChange={setTyped}
      />
      <div className="actions">
        <Button type="submit" look="dark" isBusy={save.isBusy}>
          {manager.save}
        </Button>
        <Button look="bare" isBusy={save.isBusy} onClick={onCancel}>
          {strings.common.cancel}
        </Button>
      </div>
    </Form>
  );
}

function GoodToKnow() {
  return (
    <div className="grid gap-1 border-t pt-5 text-sm text-muted-foreground">
      <h3 className="font-medium text-foreground">{manager.goodToKnow}</h3>
      {manager.facts.map((fact) => (
        <p key={fact}>{fact}</p>
      ))}
    </div>
  );
}
