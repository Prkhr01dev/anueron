import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Link, navigate } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Form } from "../../components/Form.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { strings } from "../../strings/index.ts";
import { BusinessSignUpPage } from "./BusinessSignUpPage.tsx";
import { EntryPage } from "./EntryPage.tsx";
import { takeInvitation } from "./invitation.ts";
import { NewPasswordField } from "./NewPasswordField.tsx";
import { businessSignUpQuery, useReloadSession } from "./session.ts";

export function SignUpPage({ invitation }: { invitation: string | null }) {
  const token = useInvitation(invitation);
  if (!token) return <WithoutInvitation />;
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
        is_open ? (
          <BusinessSignUpPage />
        ) : (
          <EntryPage title={strings.session.signUp} intro={strings.session.noInvitation}>
            <Link className="text-link" href="/">
              {strings.session.toSignIn}
            </Link>
          </EntryPage>
        )
      }
    </QueryView>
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

/** A second link opened in the same tab changes only the fragment, so the page does not reload. */
function useInvitation(first: string | null): string | null {
  const [token, setToken] = useState(first);
  useEffect(() => {
    const takeNext = () => {
      const next = takeInvitation();
      if (next) setToken(next);
    };
    window.addEventListener("hashchange", takeNext);
    return () => window.removeEventListener("hashchange", takeNext);
  }, []);
  return token;
}
