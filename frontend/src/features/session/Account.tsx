import { useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client.ts";
import { forgetUser } from "../../api/queryClient.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";

export function Account() {
  const user = useUser();
  const client = useQueryClient();
  const signOut = useSubmit({
    send: () => api("delete", "/api/v1/session"),
    onSuccess: () => forgetUser(client),
  });
  return (
    <div className="account">
      <p>
        <span className="account-email">{user.email}</span>
        <span className="muted">{strings.session.roles[user.role]}</span>
      </p>
      <Button isBusy={signOut.isBusy} onClick={() => signOut.submit()}>
        {strings.session.signOut}
      </Button>
      <ErrorNotice error={signOut.error} />
    </div>
  );
}
