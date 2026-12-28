import type { Schemas } from "../api/client.ts";
import { actionName } from "./common.ts";

type Question = Schemas["PlaybookSpec"]["fields"][number];
type Direction = Schemas["PlaybookSpec"]["direction"];

const directions: Record<Direction, string> = {
  inbound: "People call us",
  outbound: "We call people",
  both: "Both ways",
};

const languages: Record<Schemas["Language"], string> = {
  "hi-IN": "Hindi (and Hinglish)",
  "en-IN": "English",
};

const types: Record<Question["type"], string> = {
  text: "Text",
  number: "Number",
  choice: "One of a list",
  date: "Date",
  line_items: "Products and quantities",
  address: "Address",
};

const approvers: Record<Schemas["StaffRole"], string> = {
  manager: "A manager or an owner",
  owner: "Only an owner",
};

const decides: Record<Schemas["StaffRole"], string> = {
  manager: "A manager or an owner decides",
  owner: "Only an owner decides",
};

const done: Record<Schemas["StaffRole"], string> = {
  manager: "after a person approves",
  owner: "after an owner approves",
};

/** What a playbook does with an action, by its key. */
const does = new Map([
  ["create_order", "Creates an order"],
  ["adjust_stock", "Changes stock"],
  ["log_feedback", "Saves feedback"],
  ["request_callback", "Notes a call back"],
]);

const recipients: Record<Schemas["Recipient"], string> = {
  owner: "The owner",
  contact: "The person on the call",
};

/** What a message is about, by what a person approved. */
const events = new Map([
  ["order.approved", "the order"],
  ["callback.approved", "the call back"],
]);

/** The same people inside a sentence. */
const told: Record<Schemas["Recipient"], string> = {
  owner: "the owner",
  contact: "the person on the call",
};

export const playbooks = {
  filter: "Playbook",
  chosen: "Chosen playbook",
  title: "Playbooks",
  playbook: "Playbook",
  intro: "Each one tells Anueron who to talk to, what to find out and what it may propose.",
  add: "Add a playbook",
  addHint: "Describe the job in a chat. You read it before it goes live.",
  empty: "No playbooks yet",
  emptyForOthers: "An owner describes the calls. The playbook then appears here.",
  emptyHint: "Tell the assistant what your calls are about. It drafts the first one with you.",
  describe: "Describe your calls",
  published: (version: number) => `Published, version ${version}`,
  unpublished: "Not published",
  hasDraft: "Draft",
  open: "Open",
  openDraft: "Open the draft",
  asks: (count: number) => (count === 1 ? "Asks 1 question" : `Asks ${count} questions`),
  does: (action: string, approve: Schemas["StaffRole"]) =>
    `${does.get(action) ?? actionName(action)}, ${done[approve]}`,
  collectsOnly: "Only collects answers",
  tryCall: "Test call",
  lately: "Last 7 days",
  noCalls: "No calls in the last 7 days",
  figures: { calls: "Calls", completed: "Completed", orders: "Led to an order" },
  versionsNote: "Published versions never change. Editing creates a new version.",

  version: "Version",
  versionName: (version: number, isPublished: boolean) =>
    `Version ${version}, ${isPublished ? "published" : "draft"}`,
  publishedAt: (when: string) => `Published ${when}`,
  notPublished: "Not published. Calls do not use it.",
  edit: "Edit",
  publish: "Publish",
  publishTitle: (version: number) => `Publish version ${version}?`,
  publishText:
    "New calls will use it. A published version can never be changed or deleted. Any later edit becomes a new version.",
  publishConfirm: (version: number) => `Publish version ${version}`,
  publishStale:
    "This changed after you opened it, so nothing was published. The current draft is shown below. Read it before you publish.",

  directions,
  languages,
  types,
  approvers,
  decides,
  recipients,

  about: "The job",
  aboutCalls: "In every call",
  speaksFor: "Speaks for",
  answersNumber: (last4: string, managerLast4: string | null) =>
    `Answers the number that ends in ${last4}. ${
      managerLast4
        ? `It passes callers who ask for a person to the number that ends in ${managerLast4}.`
        : "It promises a call back to callers who ask for a person."
    }`,
  changeNumber: "Change",
  isPublished: "Published",
  shownVersion: "Showing",
  howItGoes: "How a call goes",
  saysFirst: "It says",
  thenAsks: "It asks",
  thenProposes: "It proposes, and a person decides",
  thenTells: "After approval",
  /** Who hears of it, once a person approved. */
  told: (event: string, to: readonly Schemas["Recipient"][]) => {
    const thing = events.get(event) ?? "it";
    if (to.length === 0) return `Nobody is told about ${thing} on WhatsApp.`;
    const who = to.map((each) => told[each]).join(" and ");
    return `${who.charAt(0).toUpperCase()}${who.slice(1)} ${to.length === 1 ? "is" : "are"} told about ${thing} on WhatsApp.`;
  },
  parts: "Parts of this playbook",
  unsaved: "Changes not saved yet",
  allSaved: "No changes yet",
  noText: "Nothing written yet",
  direction: "Direction",
  goal: "Goal",
  spokenLanguages: "Languages",
  opening: "First words of every call",
  openingNote: "The notice that this is an AI and a recorded call cannot be removed.",
  handOver: "Hand over to a person when",
  words: "What it says",
  questions: "Questions",
  questionsHint: "In this order. Open one to change it.",
  required: "Answer needed",
  limits: (question: Question): string => {
    switch (question.type) {
      case "text":
        return `Up to ${question.max_length} characters`;
      case "number":
        return `From ${question.min} to ${question.max}`;
      case "choice":
        return question.options.join(", ");
      case "date":
        return `Up to ${question.within_days} days after the call`;
      case "line_items":
        return `Up to ${question.max_items} products, ${question.max_quantity} of each`;
      case "address":
        return "Where the goods should go";
    }
  },
  actions: "What it may propose",
  noActions: "Nothing. This playbook only collects answers.",
  basedOn: "Based on the answer to",
  approvedBy: "Who approves",
  messages: "WhatsApp messages after approval",
  noMessages: "Nobody is messaged.",

  editTitle: (name: string) => `Edit ${name}`,
  newVersion: (current: number) =>
    `Version ${current} is published and stays as it is. Saving starts version ${current + 1} as a draft.`,
  sameDraft: (version: number) => `You are editing the draft of version ${version}.`,
  stale:
    "The version on the server is newer than the one you opened, so this save was refused. It may be someone else's, or your own last attempt if its answer never arrived. Copy anything you want to keep, then load the latest version.",
  loadLatest: "Discard my changes and load the latest",
  save: "Save draft",
  name: "Name",
  businessName: "Business name",
  businessNameHint:
    "Spoken in the opening notice. For calls in Hindi, write it as it sounds in Hindi letters, such as शर्मा ट्रेडर्स. Latin letters may be spelled out. No punctuation.",
  openingLine: "Opening line",
  openingHint:
    "Spoken after the notice that this is an AI and a recorded call. Write it in the opening language.",
  openingLanguage: "Opening language",
  onePerLine: "One on each line.",
  handOverHint: "One on each line, at most 10.",
  question: (position: number) => `Question ${position}`,
  ask: "What to ask",
  key: "Short name",
  keyHint: "Small letters, digits and underscores, such as needed_by.",
  keyPattern: "Start with a small letter. Use only small letters, digits and underscores.",
  type: "Kind of answer",
  usedByAction: (action: string) =>
    `"${action}" uses this answer, so its kind cannot change and it cannot be removed.`,
  maxLength: "Most characters",
  min: "Lowest",
  max: "Highest",
  options: "Options",
  withinDays: "Latest date, in days after the call",
  maxItems: "Most products",
  maxQuantity: "Most of one product",
  addQuestion: "Add a question",
  removeQuestion: "Remove this question",
  actionsFixed: "Actions and messages cannot be added or removed here.",
};
