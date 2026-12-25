import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";
import { Invitations } from "./Invitations.tsx";
import { InviteForm } from "./InviteForm.tsx";
import { Users } from "./Users.tsx";

export function TeamPage() {
  return (
    <Page title={strings.team.title} intro={strings.team.intro}>
      <div className="two-columns">
        <div className="column">
          <Users />
          <Invitations />
        </div>
        <InviteForm />
      </div>
    </Page>
  );
}
