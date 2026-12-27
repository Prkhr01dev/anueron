import { useState } from "react";
import { api } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import { NewPasswordField } from "../session/NewPasswordField.tsx";
import { SettingsPart } from "./SettingsPart.tsx";

const { team, session } = strings;

export function PasswordForm() {
  const { email } = useUser();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [isDone, setIsDone] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const change = useSubmit({
    send: () =>
      api("put", "/api/v1/session/password", {
        body: { current_password: current, new_password: next },
      }),
    onSuccess: () => {
      setCurrent("");
      setNext("");
      setIsDone(true);
      setIsOpen(false);
    },
  });
  return (
    <SettingsPart title={session.password} note={team.passwordNote}>
      {isDone && <Notice>{team.passwordChanged}</Notice>}
      {!isOpen && (
        <div>
          <Button
            onClick={() => {
              setIsDone(false);
              setIsOpen(true);
            }}
          >
            {team.password}
          </Button>
        </div>
      )}
      {isOpen && (
        <Form error={change.error} onSubmit={() => change.submit()}>
          <TextField
            // The button that opened this has gone.
            autoFocus
            label={team.currentPassword}
            type="password"
            autoComplete="current-password"
            maxLength={128}
            required
            value={current}
            onChange={setCurrent}
          />
          <NewPasswordField
            label={session.newPassword}
            email={email}
            value={next}
            onChange={setNext}
          />
          <div className="actions">
            <Button type="submit" look="dark" isBusy={change.isBusy}>
              {team.password}
            </Button>
            <Button
              look="bare"
              isBusy={change.isBusy}
              onClick={() => {
                setCurrent("");
                setNext("");
                setIsOpen(false);
              }}
            >
              {strings.common.cancel}
            </Button>
          </div>
        </Form>
      )}
    </SettingsPart>
  );
}
