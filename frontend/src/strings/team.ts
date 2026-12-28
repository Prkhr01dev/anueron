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
  intro: "Who works with Anueron here, and what each of them may do.",
  roles: {
    title: "What each role may do",
    yes: "Yes",
    no: "No",
    rights: [
      { text: "Listen to calls and approve requests", managers: true },
      { text: "Move orders along and make test calls", managers: true },
      { text: "Edit and publish playbooks", managers: false },
      { text: "Import data and call people", managers: false },
      { text: "Invite people and change roles", managers: false },
    ],
  },
  roleHints: {
    manager: "Reviews calls and approves requests. For the day-to-day work.",
    owner: "Everything a manager does. Also sets up playbooks, data and the team.",
  } satisfies Record<StaffRole, string>,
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

  invite: "Invite someone",
  inviteAnother: "Invite another",
  role: "Role",
  sendInvite: "Create invitation link",
  linkReady: (email: string) =>
    `Send this link to ${email} yourself. It works once, for 48 hours, and is shown only now.`,
  link: "Invitation link",
  copy: "Copy link",
  copied: "Copied",
  copyFailed: "The browser did not allow copying. Select the link and copy it.",

  invitations: "Open invitations",
  noInvitations: "Nobody is waiting to join. A new invitation stays here until it is used.",
  expires: (when: string) => `Expires ${when}`,
  revoke: "Revoke",
  revokeTitle: (email: string) => `Revoke the invitation for ${email}?`,
  revokeText: "The link stops working at once. You can invite this person again later.",

  profile: {
    title: "Your profile",
    you: "About you",
    youNote: "What your team sees beside your decisions.",
    name: "Your name",
    nameHint: "Your team sees it. Leave it empty to show only your email.",
    emailNote: "You sign in with this email. It cannot be changed here.",
    role: "Role",
    roleNote: "Only another owner can change your role, on the Team page.",
    save: "Save",
    saved: "Saved.",
    business: "Business",
    businessPart: "The name of your shop or company in this app.",
    businessName: "Business name",
    businessHint:
      "Shown in this app, and used for new playbooks. For Hindi calls, write it as it sounds in Hindi letters.",
    businessNote:
      "Playbooks you already have keep the name they say in calls. Change it in each playbook.",
    openPlaybooks: "Open Playbooks",
    askOwner: "Only an owner can change it.",
  },
  /** Which playbook answers a number. */
  answers: {
    by: "Answered by",
    change: "Change playbook",
    field: "Which playbook answers this number?",
    hint: "The next call is answered with it. Calls that run now do not change.",
    only: "It is your only published playbook for incoming calls.",
    choose: "Choose",
    save: "Save",
    saved: (name: string) => `Saved. The next call is answered by ${name}.`,
    none: "Publish a playbook for incoming calls first.",
  },
  /** The person a phone call is passed on to. */
  manager: {
    title: "Phone line",
    note: "Which playbook answers your number, and who takes over when a caller asks for a person.",
    notLoaded: "The phone line could not be loaded. Try again.",
    line: (last4: string) => `Line that ends in ${last4}`,
    none: "No number is set for callers who ask for a person. The agent promises that somebody calls back.",
    rings: (last4: string) =>
      `A caller who asks for a person is passed to the number that ends in ${last4}.`,
    add: "Add a manager's number",
    change: "Change number",
    remove: "Remove number",
    field: "Manager's phone number",
    hint: "A 10-digit Indian mobile number, or + and the country code.",
    save: "Save number",
    saved: (last4: string | null) =>
      last4 ? `Saved. Calls ring the number that ends in ${last4}.` : "Saved.",
    removeTitle: "Remove the manager's number?",
    removeText: "Callers who ask for a person are then promised a call back.",
    removeConfirm: "Remove number",
    removed: "Removed. Callers are promised a call back.",
    goodToKnow: "Good to know",
    facts: [
      "It works on phone calls that come in, not on test calls in the browser.",
      "Call forwarding must be switched on once at Sarvam. Until then the manager's phone does not ring. We cannot see from here if it is on.",
      "The call may still be recorded while the manager speaks. Tell your manager.",
      "After saving, only the last 4 digits are shown.",
    ],
  },
  password: "Change password",
  passwordNote: "Changing it signs you out on your other devices.",
  currentPassword: "Current password",
  passwordChanged: "Password changed. Your other sessions were signed out.",
  sessions: "Signed-in devices",
  everywhere: "Sign out everywhere",
  everywhereIntro: "Ends every session of this account, including this one.",
  everywhereTitle: "Sign out everywhere?",
  everywhereText: "You will need to sign in again on every device, including this one.",
};
