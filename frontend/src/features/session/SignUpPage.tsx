import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Link, navigate } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Form } from "../../components/Form.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { strings } from "../../strings/index.ts";
import { BusinessSignUpPage } from "./BusinessSignUpPage.tsx";
import { EntryPage } from "./EntryPage.tsx";
import { hadLink, useLinkToken, type LinkToken } from "./linkToken.ts";
import { NewPasswordField } from "./NewPasswordField.tsx";
import { businessSignUpQuery, useReloadSession } from "./session.ts";

export function SignUpPage({ link }: { link: LinkToken | null }) {
  const token = useLinkToken(link);
  // Whoever was invited must not open a business of their own by mistake.
  if (!token)
    return hadLink(location.search) ? (
      <NoInvitation text={strings.session.openAgain} />
    ) : (
      <WithoutInvitation />
    );
  return (
    <EntryPage title={strings.session.signUp} intro={strings.session.signUpIntro}>
      <PasswordForm token={token} />
    </EntryPage>
  );
}

function WithoutInvitation() {
  const signUp = useQuery(businessSignUpQuery);
  return (
    <QueryView query={signUp}>
      {({ is_open }) =>
        is_open ? <BusinessSignUpPage /> : <NoInvitation text={strings.session.noInvitation} />
      }
    </QueryView>
  );
}

function NoInvitation({ text }: { text: string }) {
  return (
    <EntryPage title={strings.session.signUp} intro={text}>
      <Link className="text-link" href="/">
        {strings.session.toSignIn}
      </Link>
    </EntryPage>
  );
}

function PasswordForm({ token }: { token: string }) {
  const [password, setPassword] = useState("");
  const reloadSession = useReloadSession();
  const signUp = useSubmit({
    send: () => api("post", "/api/v1/sign-up", { body: { token, password } }),
    onSuccess: async () => {
      await reloadSession();
      navigate("/", { replace: true });
    },
  });
  return (
    <Form error={signUp.error} onSubmit={() => signUp.submit()}>
      <NewPasswordField
        label={strings.session.newPassword}
        value={password}
        onChange={setPassword}
      />
      <Button type="submit" look="dark" isBusy={signUp.isBusy}>
        {strings.session.signUp}
      </Button>
    </Form>
  );
}
