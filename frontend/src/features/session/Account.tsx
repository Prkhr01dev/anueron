import { useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client.ts";
import { forgetUser } from "../../api/queryClient.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { STAFF } from "../../app/roles.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";

export function Account() {
  const user = useUser();
  const client = useQueryClient();
  const signOut = useSubmit({
    send: () => api("delete", "/api/v1/session"),
    onSuccess: () => forgetUser(client),
  });
  const name = (
    <>
      <strong>{user.business_name}</strong>
      <span className="muted small">{user.name ?? user.email}</span>
      <span className="muted small">{strings.session.roles[user.role]}</span>
    </>
  );
  return (
    <div className="account">
      {STAFF.includes(user.role) ? (
        <Link className="account-name" href="/account" title={strings.team.profile.title}>
          <Icon name="account" />
          {name}
        </Link>
      ) : (
        <p className="account-name">{name}</p>
      )}
      <Button
        look="bare"
        isIcon
        aria-label={strings.session.signOut}
        title={strings.session.signOut}
        isBusy={signOut.isBusy}
        onClick={() => signOut.submit()}
      >
        <Icon name="sign_out" />
      </Button>
      <ErrorNotice error={signOut.error} />
    </div>
  );
}
