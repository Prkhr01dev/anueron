import { useState } from "react";
import { api } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Button } from "../../components/Button.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { strings } from "../../strings/index.ts";
import { EntryPage } from "./EntryPage.tsx";
import { useReloadSession } from "./session.ts";

/** Shown in place of any screen, so the person returns to the address they asked for. */
export function SignInPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const signIn = useSubmit({
    send: () => api("post", "/api/v1/session", { body: { email, password } }),
    onSuccess: useReloadSession(),
  });
  return (
    <EntryPage title={strings.session.signIn} intro={strings.session.signInIntro}>
      <Form error={signIn.error} onSubmit={() => signIn.submit()}>
        <TextField
          label={strings.session.email}
          type="email"
          autoComplete="username"
          autoCapitalize="none"
          required
          value={email}
          onChange={setEmail}
        />
        <TextField
          label={strings.session.password}
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={setPassword}
        />
        <Button type="submit" look="dark" isBusy={signIn.isBusy}>
          {strings.session.signIn}
        </Button>
      </Form>
    </EntryPage>
  );
}
