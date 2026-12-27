import type { Schemas } from "../api/client.ts";

type StaffRole = Schemas["StaffRole"];

const makeRole: Record<StaffRole, string> = { owner: "Make owner", manager: "Make manager" };
const roleTitle: Record<StaffRole, (email: string) => string> = {
  owner: (email) => `Make ${email} an owner?`,
  manager: (email) => `Make ${email} a manager?`,
};
const roleText: Record<StaffRole, string> = {
  owner:
    "Owners can publish playbooks, import data and manage the team. This person will need to sign in again.",
  manager:
    "Managers can review calls and approve proposals, but cannot publish, import or manage the team. This person will need to sign in again, and invitations they sent stop working.",
};

export const team = {
  title: "Team",
  users: "People",
  you: "You",
  deactivated: "Deactivated",
  makeRole,
  roleTitle,
  roleText,
  deactivate: "Deactivate",
  deactivateTitle: (email: string) => `Deactivate ${email}?`,
  deactivateText:
    "This person is signed out at once and cannot sign in. Invitations they sent stop working. You can reactivate the account later.",
  reactivate: "Reactivate",
  reactivateTitle: (email: string) => `Reactivate ${email}?`,
  reactivateText: "This person can sign in again with the same role and password.",
  changed: (email: string) => `Account changed: ${email}.`,
  revoked: (email: string) => `Invitation revoked: ${email}.`,
  actionFor: (action: string, email: string) => `${action}: ${email}`,

  invite: "Invite someone",
  inviteAnother: "Invite another",
  role: "Role",
  sendInvite: "Create invitation link",
  linkReady: (email: string) =>
    `Send this link to ${email} yourself. It works once, for 48 hours, and is shown only now.`,
  link: "Invitation link",
  copy: "Copy link",
  copied: "Copied.",
  copyFailed: "The browser did not allow copying. Select the link and copy it.",

  invitations: "Open invitations",
  noInvitations: "No open invitations.",
  expires: (when: string) => `Expires ${when}`,
  revoke: "Revoke",
  revokeTitle: (email: string) => `Revoke the invitation for ${email}?`,
  revokeText: "The link stops working at once. You can invite this person again later.",

  profile: {
    title: "Your profile",
    you: "About you",
    name: "Your name",
    nameHint: "Your team sees it. Leave it empty to show only your email.",
    emailNote: "You sign in with this email. It cannot be changed here.",
    role: "Role",
    roleNote: "Only another owner can change your role, on the Team page.",
    save: "Save",
    saved: "Saved.",
    business: "Business",
    businessName: "Business name",
    businessHint:
      "Shown in this app, and used for new playbooks. For Hindi calls, write it as it sounds in Hindi letters.",
    businessNote:
      "Playbooks you already have keep the name they say in calls. Change it in each playbook.",
    openPlaybooks: "Open Playbooks",
    askOwner: "Only an owner can change it.",
  },
  password: "Change password",
  currentPassword: "Current password",
  passwordChanged: "Password changed. Your other sessions were signed out.",
  sessions: "Signed-in devices",
  everywhere: "Sign out everywhere",
  everywhereIntro: "Ends every session of this account, including this one.",
  everywhereTitle: "Sign out everywhere?",
  everywhereText: "You will need to sign in again on every device, including this one.",
};
