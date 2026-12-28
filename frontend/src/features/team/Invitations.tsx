import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { Paged } from "../../components/Paged.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { RowMenu } from "../../components/RowMenu.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { Badge } from "../../components/ui/Badge.tsx";
import { Frame, FrameHeader, FramePanel, FrameTitle } from "../../components/ui/Frame.tsx";
import { formatDateTime } from "../../format.ts";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { INVITATIONS_KEY } from "./queries.ts";

const { team, session } = strings;

export function Invitations() {
  const invitations = usePages({
    queryKey: INVITATIONS_KEY,
    load: (query, signal) => api("get", "/api/v1/invitations", { query, signal }),
  });
  const { total = 0 } = invitations;
  return (
    <Frame>
      <FrameHeader>
        <FrameTitle>{team.invitations}</FrameTitle>
        {total > 0 && <span className="text-muted-foreground">{total}</span>}
      </FrameHeader>
      <FramePanel className="py-1">
        <QueryView query={invitations}>
          {(open) =>
            open.length === 0 ? (
              <p className="py-4 text-muted-foreground">{team.noInvitations}</p>
            ) : (
              <Paged label={team.invitations} pages={invitations}>
                <ul className="divide-y">
                  {open.map((invitation) => (
                    <li key={invitation.id}>
                      <InvitationRow {...invitation} />
                    </li>
                  ))}
                </ul>
              </Paged>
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
    <div className="flex min-h-16 items-center gap-3.5 py-2.5">
      <Avatar name={email} isPale />
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1">
        <div className="min-w-0 flex-[1_1_12rem]">
          <strong className="font-semibold wrap-anywhere">{email}</strong>
          <p className="text-[0.8125rem] text-muted-foreground">
            {team.expires(formatDateTime(expires_at))}
          </p>
        </div>
        <Badge variant={role === "owner" ? "info" : "muted"}>{session.roles[role]}</Badge>
      </div>
      <RowMenu
        name={email}
        items={[{ label: team.revoke, tone: "danger", onSelect: () => setIsRevoking(true) }]}
      />
      {isRevoking && (
        <ConfirmDialog
          title={team.revokeTitle(email)}
          text={team.revokeText}
          confirm={team.revoke}
          isDestructive
          send={() =>
            api("delete", "/api/v1/invitations/{invitation_id}", { path: { invitation_id: id } })
          }
          onSuccess={async () => {
            await client.invalidateQueries({ queryKey: INVITATIONS_KEY });
            toast(team.revoked(email));
          }}
          onClose={() => setIsRevoking(false)}
        />
      )}
    </div>
  );
}
