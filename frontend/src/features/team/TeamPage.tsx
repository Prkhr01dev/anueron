import { useState } from "react";
import { Button } from "../../components/Button.tsx";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";
import { Invitations } from "./Invitations.tsx";
import { InviteDialog } from "./InviteDialog.tsx";
import { Users } from "./Users.tsx";

export function TeamPage() {
  const [isInviting, setIsInviting] = useState(false);
  return (
    <Page
      title={strings.team.title}
      aside={
        <Button look="dark" aria-haspopup="dialog" onClick={() => setIsInviting(true)}>
          {strings.team.invite}
        </Button>
      }
    >
      <div className="column narrow">
        <Users />
        <Invitations />
      </div>
      {isInviting && <InviteDialog onClose={() => setIsInviting(false)} />}
    </Page>
  );
}
