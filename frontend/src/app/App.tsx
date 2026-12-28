import { useQuery } from "@tanstack/react-query";
import { QueryView } from "../components/QueryView.tsx";
import { DemoPage } from "../features/demo/DemoPage.tsx";
import type { LinkToken } from "../features/session/linkToken.ts";
import { ResetPasswordPage } from "../features/session/ResetPasswordPage.tsx";
import { sessionQuery } from "../features/session/session.ts";
import { SignInPage } from "../features/session/SignInPage.tsx";
import { SignUpPage } from "../features/session/SignUpPage.tsx";
import { useAddress, usePath } from "./router.tsx";
import { ScreenBoundary } from "./ScreenBoundary.tsx";
import { Shell } from "./Shell.tsx";
import { UserContext } from "./user.ts";

/** `link` holds the token from the address that opened the app, if there was one. */
export function App({ link }: { link: LinkToken | null }) {
  const address = useAddress();
  return (
    <ScreenBoundary address={address}>
      <AnyPage link={link} />
    </ScreenBoundary>
  );
}

function AnyPage({ link }: { link: LinkToken | null }) {
  const path = usePath();
  if (path === "/sign-up") return <SignUpPage link={link} />;
  if (path === "/reset-password") return <ResetPasswordPage link={link} />;
  if (path === "/demo") return <DemoPage link={link} />;
  return <SignedInApp />;
}

function SignedInApp() {
  const session = useQuery(sessionQuery);
  return (
    <QueryView query={session}>
      {(user) =>
        user ? (
          <UserContext value={user}>
            <Shell key={`${user.id} ${user.role}`} />
          </UserContext>
        ) : (
          <SignInPage />
        )
      }
    </QueryView>
  );
}
