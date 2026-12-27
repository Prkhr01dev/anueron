import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Collapsible } from "../../components/ui/Collapsible.tsx";
import { strings } from "../../strings/index.ts";
import { EntryPage } from "./EntryPage.tsx";
import { PasswordField } from "./PasswordField.tsx";
import { businessSignUpQuery, useReloadSession } from "./session.ts";

/** Shown in place of any screen, so the person returns to the address they asked for. */
export function SignInPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const signIn = useSubmit({
    send: () => api("post", "/api/v1/session", { body: { email, password } }),
    onSuccess: useReloadSession(),
  });
  // Until this is known, and if it fails, the page says what is always true.
  const isOpen = useQuery(businessSignUpQuery).data?.is_open ?? false;
  return (
    <EntryPage
      title={strings.session.welcome}
      note={isOpen ? <NewHere /> : strings.session.signInIntro}
    >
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
        <PasswordField
          label={strings.session.password}
          autoComplete="current-password"
          value={password}
          onChange={setPassword}
        />
        <Button type="submit" look="dark" isBusy={signIn.isBusy}>
          {strings.session.signIn}
        </Button>
      </Form>
      <Collapsible title={strings.session.forgot}>
        <p className="pb-2 text-muted-foreground">{strings.session.forgotHelp}</p>
      </Collapsible>
    </EntryPage>
  );
}

function NewHere() {
  return (
    <>
      {strings.session.newHere}{" "}
      <Link className="text-link" href="/sign-up">
        {strings.session.business.create}
      </Link>
    </>
  );
}
