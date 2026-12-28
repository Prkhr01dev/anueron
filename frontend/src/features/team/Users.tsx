import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { useUser } from "../../app/user.ts";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { Paged } from "../../components/Paged.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { RowMenu } from "../../components/RowMenu.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { Badge } from "../../components/ui/Badge.tsx";
import { Frame, FrameHeader, FramePanel, FrameTitle } from "../../components/ui/Frame.tsx";
import { Tag } from "../../components/Tag.tsx";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { INVITATIONS_KEY, USERS_KEY } from "./queries.ts";
import { actionsFor, type UserAction } from "./userActions.ts";

type TeamMember = Schemas["UserDetail"];

const { team, session } = strings;

export function Users() {
  const users = usePages({
    queryKey: USERS_KEY,
    load: (query, signal) => api("get", "/api/v1/users", { query, signal }),
  });
  return (
    <Frame>
      <FrameHeader>
        <FrameTitle>{team.users}</FrameTitle>
        {users.total !== undefined && <span className="text-muted-foreground">{users.total}</span>}
      </FrameHeader>
      <FramePanel className="py-1">
        <QueryView query={users}>
          {(people) => (
            <Paged label={team.users} pages={users}>
              <ul className="divide-y">
                {people.map((member) => (
                  <li key={member.id}>
                    <MemberRow member={member} />
                  </li>
                ))}
              </ul>
            </Paged>
          )}
        </QueryView>
      </FramePanel>
    </Frame>
  );
}

function MemberRow({ member }: { member: TeamMember }) {
  const [chosen, setChosen] = useState<UserAction | null>(null);
  const isSelf = useUser().id === member.id;
  return (
    <div className="flex min-h-16 items-center gap-3.5 py-2.5">
      <Avatar name={member.name ?? member.email} isPale={!member.is_active} />
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1">
        <div className="min-w-0 flex-[1_1_12rem]">
          <p className="flex flex-wrap items-center gap-x-2">
            <strong className="font-semibold wrap-anywhere">{member.name ?? member.email}</strong>
            {isSelf && <span className="text-[0.8125rem] text-faint">{team.you}</span>}
          </p>
          {member.name !== null && (
            <p className="text-[0.8125rem] wrap-anywhere text-muted-foreground">{member.email}</p>
          )}
          {!member.is_active && <Tag text={team.deactivated} />}
        </div>
        <Badge variant={member.role === "owner" ? "info" : "muted"}>
          {session.roles[member.role]}
        </Badge>
      </div>
      {/* As wide as the menu, so that the roles stay under each other. */}
      <div className="w-(--control) shrink-0">
        {!isSelf && (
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
      isDestructive={action.change.is_active === false}
      send={() =>
        api("patch", "/api/v1/users/{user_id}", { path: { user_id: id }, body: action.change })
      }
      // The server also revokes the open invitations this person sent.
      onSuccess={async () => {
        await Promise.all([
          client.invalidateQueries({ queryKey: USERS_KEY }),
          client.invalidateQueries({ queryKey: INVITATIONS_KEY }),
        ]);
        toast(team.changed(email));
      }}
      onClose={onClose}
    />
  );
}
