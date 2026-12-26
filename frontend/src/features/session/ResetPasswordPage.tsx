import { useState } from "react";
import { api } from "../../api/client.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { Link, navigate } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Form } from "../../components/Form.tsx";
import { strings } from "../../strings/index.ts";
import { EntryPage } from "./EntryPage.tsx";
import { useLinkToken, type LinkToken } from "./linkToken.ts";
import { NewPasswordField } from "./NewPasswordField.tsx";
import { useReloadSession } from "./session.ts";

const { session } = strings;

/** For the link that the person who runs the server made with `reset-password`. */
export function ResetPasswordPage({ link }: { link: LinkToken | null }) {
  const token = useLinkToken(link);
  return (
    <EntryPage title={session.reset.title} intro={token ? session.reset.intro : session.reset.none}>
      {token ? (
        // A second link is a new start.
        <NewPasswordForm key={token} token={token} />
      ) : (
        <Link className="text-link" href="/">
          {session.toSignIn}
        </Link>
      )}
    </EntryPage>
  );
}

function NewPasswordForm({ token }: { token: string }) {
  const [password, setPassword] = useState("");
  const reloadSession = useReloadSession();
  const reset = useSubmit({
    send: () => api("post", "/api/v1/password-reset", { body: { token, password } }),
    onSuccess: async () => {
      await reloadSession();
      navigate("/", { replace: true });
    },
  });
  return (
    <Form error={reset.error} onSubmit={() => reset.submit()}>
      <NewPasswordField label={session.newPassword} value={password} onChange={setPassword} />
      <Button type="submit" look="dark" isBusy={reset.isBusy}>
        {session.reset.save}
      </Button>
    </Form>
  );
}
