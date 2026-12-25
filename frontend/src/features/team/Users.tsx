import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { Tag } from "../../components/Tag.tsx";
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
          <ul className="rows">
            {people.map((member) => (
              <li key={member.id}>
                <MemberRow member={member} />
              </li>
            ))}
          </ul>
        )}
      </QueryView>
    </Section>
  );
}

function MemberRow({ member }: { member: TeamMember }) {
  const [chosen, setChosen] = useState<UserAction | null>(null);
  const isSelf = useUser().id === member.id;
  return (
    <div className="split">
      <span className="list-main">
        <strong>{member.email}</strong>
        <span className="muted">{session.roles[member.role]}</span>
      </span>
      <span className="row-side">
        {!member.is_active && <Tag text={team.deactivated} />}
        {isSelf ? (
          <Tag tone="info" text={team.you} />
        ) : (
          actionsFor(member).map((action) => (
            <Button
              key={action.label}
              aria-label={team.actionFor(action.label, member.email)}
              onClick={() => setChosen(action)}
            >
              {action.label}
            </Button>
          ))
        )}
      </span>
      {chosen && <ChangeMember id={member.id} action={chosen} onClose={() => setChosen(null)} />}
    </div>
  );
}

interface ChangeMemberProps {
  id: string;
  action: UserAction;
  onClose: () => void;
}

function ChangeMember({ id, action, onClose }: ChangeMemberProps) {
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
      onSuccess={() =>
        Promise.all([
          client.invalidateQueries(usersQuery),
          client.invalidateQueries(invitationsQuery),
        ])
      }
      onClose={onClose}
    />
  );
}
