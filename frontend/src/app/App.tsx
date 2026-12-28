import { useQuery } from "@tanstack/react-query";
import { useEffect, type ReactNode } from "react";
import type { Role } from "../api/client.ts";
import { QueryView } from "../components/QueryView.tsx";
import { DemoPage } from "../features/demo/DemoPage.tsx";
import type { LinkToken } from "../features/session/linkToken.ts";
import { ResetPasswordPage } from "../features/session/ResetPasswordPage.tsx";
import { sessionQuery } from "../features/session/session.ts";
import { SignInPage } from "../features/session/SignInPage.tsx";
import { SignUpPage } from "../features/session/SignUpPage.tsx";
import { startPageOf } from "./navigation.ts";
import { navigate, useAddress, usePath } from "./router.tsx";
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
  if (path === "/demo") return <DemoPage link={link} />;
  if (path !== "/sign-up" && path !== "/reset-password") return <SignedInApp />;
  const page = path === "/sign-up" ? <SignUpPage link={link} /> : <ResetPasswordPage link={link} />;
  // A link is for whoever opened it, even in a browser where somebody is signed in.
  return link?.path === path ? page : <ForSignedOut>{page}</ForSignedOut>;
}

function ForSignedOut({ children }: { children: ReactNode }) {
  const { data: user, isPending } = useQuery(sessionQuery);
  if (isPending) return null;
  return user ? <ToStart role={user.role} /> : children;
}

function ToStart({ role }: { role: Role }) {
  useEffect(() => navigate(startPageOf(role), { replace: true }), [role]);
  return null;
}

function SignedInApp() {
  const path = usePath();
  const session = useQuery(sessionQuery);
  return (
    <QueryView query={session}>
      {(user) => {
        if (!user) return <SignInPage />;
        if (path === "/sign-in") return <ToStart role={user.role} />;
        return (
          <UserContext value={user}>
            <Shell key={`${user.id} ${user.role}`} />
          </UserContext>
        );
      }}
    </QueryView>
  );
}
