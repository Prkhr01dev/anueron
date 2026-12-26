import { useQuery } from "@tanstack/react-query";
import { QueryView } from "../components/QueryView.tsx";
import { sessionQuery } from "../features/session/session.ts";
import { SignInPage } from "../features/session/SignInPage.tsx";
import { SignUpPage } from "../features/session/SignUpPage.tsx";
import { usePath } from "./router.tsx";
import { Shell } from "./Shell.tsx";
import { UserContext } from "./user.ts";

/** `invitation` is the token from the link that opened the app, if there was one. */
export function App({ invitation }: { invitation: string | null }) {
  const path = usePath();
  return path === "/sign-up" ? <SignUpPage invitation={invitation} /> : <SignedInApp />;
}

function SignedInApp() {
  const session = useQuery(sessionQuery);
  return (
    <QueryView query={session}>
      {(user) =>
        user ? (
          <UserContext value={user}>
            <Shell />
          </UserContext>
        ) : (
          <SignInPage />
        )
      }
    </QueryView>
  );
}
