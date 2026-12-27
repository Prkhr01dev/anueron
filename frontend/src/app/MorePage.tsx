import { useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client.ts";
import { forgetUser } from "../api/queryClient.ts";
import { useSubmit } from "../api/useSubmit.ts";
import { Button } from "../components/Button.tsx";
import { Icon } from "../components/Icon.tsx";
import { ErrorNotice } from "../components/Notice.tsx";
import { Page } from "../components/Page.tsx";
import { PlainText } from "../components/PlainText.tsx";
import { Avatar } from "../components/ui/Avatar.tsx";
import { Badge } from "../components/ui/Badge.tsx";
import { strings } from "../strings/index.ts";
import { moreFor } from "./navigation.ts";
import { STAFF } from "./roles.ts";
import { Link } from "./router.tsx";
import { useUser } from "./user.ts";

const { session, shell } = strings;

/** What the phone's bottom bar has no room for. */
export function MorePage() {
  const { role } = useUser();
  const client = useQueryClient();
  const signOut = useSubmit({
    send: () => api("delete", "/api/v1/session"),
    onSuccess: () => forgetUser(client),
  });
  return (
    <Page title={shell.more}>
      <div className="grid max-w-xl gap-6">
        <Who />
        {moreFor(role).map(({ name, items }) => (
          <section key={name} aria-label={name}>
            <h2 className="mb-2 px-1 font-sans text-[0.8125rem] font-medium tracking-normal text-faint">
              {name}
            </h2>
            <ul className="divide-y overflow-clip rounded-xl border bg-background">
              {items.map(({ href, icon, label }) => (
                <li key={href}>
                  <Link
                    className="flex min-h-14 items-center gap-3.5 px-3.5 font-medium no-underline transition-colors duration-100 hover:bg-muted focus-visible:-outline-offset-2 active:bg-muted"
                    href={href}
                  >
                    <span className="inline-flex size-9 items-center justify-center rounded-lg bg-info text-info-foreground">
                      <Icon name={icon} />
                    </span>
                    <span className="flex-1">{label}</span>
                    <span className="text-faint">
                      <Icon name="right" look="small" />
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
        <ErrorNotice error={signOut.error} />
        <Button isBusy={signOut.isBusy} onClick={() => signOut.submit()}>
          <Icon name="sign_out" look="small" />
          {session.signOut}
        </Button>
      </div>
    </Page>
  );
}

function Who() {
  const { name, email, role, business_name } = useUser();
  const who = (
    <>
      <Avatar name={name ?? email} size="lg" />
      <span className="grid min-w-0 flex-1 gap-1">
        <strong className="font-heading text-xl leading-tight font-normal wrap-anywhere">
          <PlainText text={name ?? email} />
        </strong>
        <span className="flex flex-wrap items-center gap-2 wrap-anywhere text-muted-foreground">
          <Badge variant="info">{session.roles[role]}</Badge>
          <PlainText text={business_name} />
        </span>
      </span>
    </>
  );
  if (!STAFF.includes(role)) return <p className="flex items-center gap-4">{who}</p>;
  return (
    <Link className="flex items-center gap-4 rounded-xl no-underline" href="/account">
      {who}
      <span className="text-faint">
        <Icon name="right" look="small" />
      </span>
    </Link>
  );
}
