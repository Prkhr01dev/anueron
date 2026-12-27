import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { InPages } from "../../components/InPages.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { Badge } from "../../components/ui/Badge.tsx";
import { Frame, FrameHeader, FramePanel, FrameTitle } from "../../components/ui/Frame.tsx";
import { formatDateTime } from "../../format.ts";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { invitationsQuery } from "./queries.ts";

const { team, session } = strings;

export function Invitations() {
  const invitations = useQuery(invitationsQuery);
  return (
    <Frame>
      <FrameHeader>
        <FrameTitle>{team.invitations}</FrameTitle>
        {invitations.data && invitations.data.length > 0 && (
          <span className="text-muted-foreground">{invitations.data.length}</span>
        )}
      </FrameHeader>
      <FramePanel className="py-1">
        <QueryView query={invitations}>
          {(open) =>
            open.length === 0 ? (
              <p className="py-4 text-muted-foreground">{team.noInvitations}</p>
            ) : (
              <InPages label={team.invitations} rows={open}>
                {(shown) => (
                  <ul className="divide-y">
                    {shown.map((invitation) => (
                      <li key={invitation.id}>
                        <InvitationRow {...invitation} />
                      </li>
                    ))}
                  </ul>
                )}
              </InPages>
            )
          }
        </QueryView>
      </FramePanel>
    </Frame>
  );
}

function InvitationRow({ id, email, role, expires_at }: Schemas["InvitationDetail"]) {
  const [isRevoking, setIsRevoking] = useState(false);
  const client = useQueryClient();
  return (
    <div className="flex min-h-16 flex-wrap items-center gap-x-3.5 gap-y-2 py-2.5">
      <Avatar name={email} isPale />
      <div className="min-w-0 flex-1 basis-40">
        <strong className="font-semibold wrap-anywhere">{email}</strong>
        <p className="text-[0.8125rem] text-muted-foreground">
          {team.expires(formatDateTime(expires_at))}
        </p>
      </div>
      <Badge variant={role === "owner" ? "info" : "muted"}>{session.roles[role]}</Badge>
      <Button aria-label={team.actionFor(team.revoke, email)} onClick={() => setIsRevoking(true)}>
        {team.revoke}
      </Button>
      {isRevoking && (
        <ConfirmDialog
          title={team.revokeTitle(email)}
          text={team.revokeText}
          confirm={team.revoke}
          send={() =>
            api("delete", "/api/v1/invitations/{invitation_id}", { path: { invitation_id: id } })
          }
          onSuccess={async () => {
            await client.invalidateQueries(invitationsQuery);
            toast(team.revoked(email));
          }}
          onClose={() => setIsRevoking(false)}
        />
      )}
    </div>
  );
}
