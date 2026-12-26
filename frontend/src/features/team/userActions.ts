import type { Schemas } from "../../api/client.ts";
import { strings } from "../../strings/index.ts";

export interface UserAction {
  label: string;
  title: string;
  text: string;
  change: Schemas["UserChange"];
}

/** What an owner may do to another account. A demo account can only be switched on and off. */
export function actionsFor({ email, role, is_active }: Schemas["UserDetail"]): UserAction[] {
  const { team } = strings;
  if (!is_active) {
    return [
      {
        label: team.reactivate,
        title: team.reactivateTitle(email),
        text: team.reactivateText,
        change: { is_active: true },
      },
    ];
  }
  const deactivate = {
    label: team.deactivate,
    title: team.deactivateTitle(email),
    text: team.deactivateText,
    change: { is_active: false },
  };
  if (role === "demo") return [deactivate];
  const other = role === "owner" ? "manager" : "owner";
  const changeRole = {
    label: team.makeRole[other],
    title: team.roleTitle[other](email),
    text: team.roleText[other],
    change: { role: other } as const,
  };
  return [changeRole, deactivate];
}
