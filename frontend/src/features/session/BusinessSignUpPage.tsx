import { useState } from "react";
import { api } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Link, navigate } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Icon } from "../../components/Icon.tsx";
import { strings } from "../../strings/index.ts";
import { EntryPage } from "./EntryPage.tsx";
import { NewPasswordField } from "./NewPasswordField.tsx";
import { useReloadSession } from "./session.ts";

const text = strings.session.business;

/** Opens a new business with its first owner. */
export function BusinessSignUpPage() {
  return (
    <EntryPage
      title={text.title}
      intro={text.intro}
      note={
        <>
          {text.haveAccount}{" "}
          <Link className="text-link" href="/">
            {strings.session.signIn}
          </Link>
        </>
      }
    >
      <p className="flex gap-2.5 border-y py-3">
        <Icon name="mic" />
        {strings.plan.signUp}
      </p>
      <BusinessForm />
    </EntryPage>
  );
}

function BusinessForm() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const reloadSession = useReloadSession();
  const signUp = useSubmit({
    send: () =>
      api("post", "/api/v1/sign-up/business", { body: { business_name: name, email, password } }),
    onSuccess: async () => {
      await reloadSession();
      navigate("/", { replace: true });
    },
  });
  return (
    <Form error={signUp.error} onSubmit={() => signUp.submit()}>
      <TextField
        label={text.name}
        hint={text.nameHint}
        autoComplete="organization"
        maxLength={100}
        required
        value={name}
        onChange={setName}
      />
      <TextField
        label={strings.session.email}
        hint={text.emailHint}
        type="email"
        autoComplete="username"
        autoCapitalize="none"
        maxLength={254}
        required
        value={email}
        onChange={setEmail}
      />
      <NewPasswordField
        label={strings.session.password}
        email={email}
        value={password}
        onChange={setPassword}
      />
      <Button type="submit" look="dark" isBusy={signUp.isBusy}>
        {signUp.isBusy ? text.creating : text.create}
      </Button>
    </Form>
  );
}
