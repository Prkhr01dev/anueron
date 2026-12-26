import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { InPages } from "../../components/InPages.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { formatDateTime } from "../../format.ts";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { invitationsQuery } from "./queries.ts";

const { team, session } = strings;

export function Invitations() {
  const invitations = useQuery(invitationsQuery);
  return (
    <Section title={team.invitations}>
      <QueryView query={invitations}>
        {(open) =>
          open.length === 0 ? (
            <p className="muted">{team.noInvitations}</p>
          ) : (
            <InPages label={team.invitations} rows={open}>
              {(shown) => (
                <ul className="settings">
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
    </Section>
  );
}

function InvitationRow({ id, email, role, expires_at }: Schemas["InvitationDetail"]) {
  const [isRevoking, setIsRevoking] = useState(false);
  const client = useQueryClient();
  return (
    <div className="setting">
      <div>
        <strong className="wrap-anywhere">{email}</strong>
        <p className="muted small">
          {session.roles[role]} · {team.expires(formatDateTime(expires_at))}
        </p>
      </div>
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
