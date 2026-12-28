import { useState } from "react";
import { api } from "../../api/client.ts";
import { problemsOf } from "../../api/errors.ts";
import { problemOf } from "../../api/fieldNames.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Button } from "../../components/Button.tsx";
import { Dialog } from "../../components/Dialog.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { SHARING } from "./queries.ts";

const { sharing } = strings.demo;

interface ShareDialogProps {
  callId: string;
  /** Their agreement to a public demo is saved already. */
  hasAgreed: boolean;
  onShared: () => Promise<unknown>;
  onClose: () => void;
}

/** The person agreed and an owner listened: no program can tell either, so the owner says it. */
export function ShareDialog({ callId, hasAgreed, onShared, onClose }: ShareDialogProps) {
  const [agreedOn, setAgreedOn] = useState("");
  const [method, setMethod] = useState("");
  const share = useSubmit({
    send: () =>
      api("put", SHARING, {
        path: { call_id: callId },
        body: {
          has_listened: true,
          ...(!hasAgreed && { agreement: { agreed_on: agreedOn, method } }),
        },
      }),
    onSuccess: async () => {
      await onShared();
      onClose();
    },
  });
  const problems = problemsOf(share.error);
  return (
    <Dialog title={sharing.ask} isBusy={share.isBusy} onClose={onClose}>
      <Form error={share.error} onSubmit={() => share.submit()}>
        <p>{sharing.whoSees}</p>
        {!hasAgreed && (
          <fieldset className="field-group">
            <legend>{sharing.agreement}</legend>
            <p>{sharing.agreementText}</p>
            <div className="field-row">
              <TextField
                label={sharing.agreedOn}
                type="date"
                max={todayInIndia()}
                required
                problem={problemOf(problems, "agreement.agreed_on")}
                value={agreedOn}
                onChange={setAgreedOn}
              />
              <TextField
                label={sharing.method}
                hint={sharing.methodHint}
                maxLength={200}
                autoComplete="off"
                required
                problem={problemOf(problems, "agreement.method")}
                value={method}
                onChange={setMethod}
              />
            </div>
          </fieldset>
        )}
        <label className="checkbox">
          <input type="checkbox" required />
          {sharing.listened}
        </label>
        <div className="actions">
          <Button isBusy={share.isBusy} onClick={onClose}>
            {strings.common.cancel}
          </Button>
          <Button type="submit" look="dark" isBusy={share.isBusy}>
            {sharing.confirm}
          </Button>
        </div>
      </Form>
    </Dialog>
  );
}
