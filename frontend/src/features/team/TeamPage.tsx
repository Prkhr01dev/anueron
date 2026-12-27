import { useState } from "react";
import { Button } from "../../components/Button.tsx";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";
import { Invitations } from "./Invitations.tsx";
import { InviteDialog } from "./InviteDialog.tsx";
import { RolesCard } from "./RolesCard.tsx";
import { Users } from "./Users.tsx";

export function TeamPage() {
  const [isInviting, setIsInviting] = useState(false);
  return (
    <Page
      title={strings.team.title}
      intro={strings.team.intro}
      aside={
        <Button look="dark" aria-haspopup="dialog" onClick={() => setIsInviting(true)}>
          {strings.team.invite}
        </Button>
      }
    >
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="grid min-w-0 gap-5">
          <Users />
          <Invitations />
        </div>
        <RolesCard />
      </div>
      {isInviting && <InviteDialog onClose={() => setIsInviting(false)} />}
    </Page>
  );
}
