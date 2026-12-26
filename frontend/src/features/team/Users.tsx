import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { useUser } from "../../app/user.ts";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { InPages } from "../../components/InPages.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { RowMenu } from "../../components/RowMenu.tsx";
import { Section } from "../../components/Section.tsx";
import { Tag } from "../../components/Tag.tsx";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { invitationsQuery, usersQuery } from "./queries.ts";
import { actionsFor, type UserAction } from "./userActions.ts";

type TeamMember = Schemas["UserDetail"];

const { team, session } = strings;

export function Users() {
  const users = useQuery(usersQuery);
  return (
    <Section title={team.users}>
      <QueryView query={users}>
        {(people) => (
          <InPages label={team.users} rows={people}>
            {(shown) => (
              <ul className="settings">
                {shown.map((member) => (
                  <li key={member.id}>
                    <MemberRow member={member} />
                  </li>
                ))}
              </ul>
            )}
          </InPages>
        )}
      </QueryView>
    </Section>
  );
}

function MemberRow({ member }: { member: TeamMember }) {
  const [chosen, setChosen] = useState<UserAction | null>(null);
  const isSelf = useUser().id === member.id;
  return (
    <div className="setting">
      <div>
        <strong className="wrap-anywhere">{member.name ?? member.email}</strong>
        {member.name !== null && <p className="muted small wrap-anywhere">{member.email}</p>}
        <p className="muted small">{session.roles[member.role]}</p>
      </div>
      <div className="setting-side">
        {!member.is_active && <Tag text={team.deactivated} />}
        {isSelf ? (
          <Tag icon="contacts" text={team.you} />
        ) : (
          <RowMenu
            name={member.email}
            items={actionsFor(member).map((action) => ({
              label: action.label,
              onSelect: () => setChosen(action),
              ...(action.change.is_active === false && { tone: "danger" as const }),
            }))}
          />
        )}
      </div>
      {chosen && (
        <ChangeMember
          id={member.id}
          email={member.email}
          action={chosen}
          onClose={() => setChosen(null)}
        />
      )}
    </div>
  );
}

interface ChangeMemberProps {
  id: string;
  email: string;
  action: UserAction;
  onClose: () => void;
}

function ChangeMember({ id, email, action, onClose }: ChangeMemberProps) {
  const client = useQueryClient();
  return (
    <ConfirmDialog
      title={action.title}
      text={action.text}
      confirm={action.label}
      send={() =>
        api("patch", "/api/v1/users/{user_id}", { path: { user_id: id }, body: action.change })
      }
      // The server also revokes the open invitations this person sent.
      onSuccess={async () => {
        await Promise.all([
          client.invalidateQueries(usersQuery),
          client.invalidateQueries(invitationsQuery),
        ]);
        toast(team.changed(email));
      }}
      onClose={onClose}
    />
  );
}
