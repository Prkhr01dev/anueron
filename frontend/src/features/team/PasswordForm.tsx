import { useState } from "react";
import { api } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Button } from "../../components/Button.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";

const { team, session } = strings;

export function PasswordForm() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [isDone, setIsDone] = useState(false);
  const change = useSubmit({
    send: () =>
      api("put", "/api/v1/session/password", {
        body: { current_password: current, new_password: next },
      }),
    onSuccess: () => {
      setCurrent("");
      setNext("");
      setIsDone(true);
    },
  });
  return (
    <Section title={team.password}>
      <Form
        error={change.error}
        onSubmit={() => {
          setIsDone(false);
          change.submit();
        }}
      >
        {isDone && <Notice>{team.passwordChanged}</Notice>}
        <TextField
          label={team.currentPassword}
          type="password"
          autoComplete="current-password"
          maxLength={128}
          required
          value={current}
          onChange={setCurrent}
        />
        <TextField
          label={session.newPassword}
          hint={session.passwordRules}
          type="password"
          autoComplete="new-password"
          minLength={12}
          maxLength={128}
          required
          value={next}
          onChange={setNext}
        />
        <Button type="submit" look="dark" isBusy={change.isBusy}>
          {team.password}
        </Button>
      </Form>
    </Section>
  );
}
