import type { FileKind } from "../features/home/assistant.ts";
import type { StepName } from "../features/home/setup.ts";
import { counted } from "./counted.ts";

const steps: Record<StepName, { title: string; text: string; action: string }> = {
  describe: {
    title: "Say what your phone should do",
    text: "You get a call to read.",
    action: "Describe it",
  },
  publish: {
    title: "Check and publish the draft",
    text: "Nothing answers or calls until you do.",
    action: "Open it",
  },
  people: {
    title: "Add your contacts",
    text: "Excel, CSV or PDF. Only people who agreed are called.",
    action: "Add a file",
  },
  test: {
    title: "Hear it in a test call",
    text: "In this browser. Nobody else is called.",
    action: "Test",
  },
  launch: {
    title: "Make the first calls",
    text: "You see who is called, and the cost, before anything starts.",
    action: "Choose people",
  },
  answer: {
    title: "Take the first real call",
    text: "Done when somebody has called your number.",
    action: "See the playbook",
  },
};

const fileKinds: Record<FileKind, string> = {
  contacts: "Contacts",
  products: "Products",
};

const people = (count: number) => counted(count, "person", "people");

export const home = {
  title: "Home",
  newChat: "New chat",
  history: {
    title: "History",
    none: "No chats yet. Each one you start is kept here.",
    delete: "Delete",
    deleteOne: (title: string) => `Delete the chat: ${title}`,
    deleteTitle: "Delete this chat?",
    deleteText:
      "Its messages cannot be brought back. Playbooks, contacts and calls stay as they are.",
    deleted: "Chat deleted.",
  },

  chat: "Conversation with the assistant",
  you: "You said",
  assistant: "Assistant",
  /** Each step of the assistant's work, while it goes on and once it is over. */
  work: {
    read_file: { now: "Reading the file", done: "Read the file" },
    understand: { now: "Understanding your message", done: "Understood your message" },
    look_up: { now: "Looking in your records", done: "Looked in your records" },
    draft: { now: "Writing the playbook draft", done: "Wrote the playbook draft" },
    prepare: { now: "Preparing it for you to check", done: "Prepared it for you to check" },
    write: { now: "Writing the answer", done: "Wrote the answer" },
    seconds: (count: number) => `${count} s`,
  },
  older: "Show earlier messages",
  suggestions: "Suggested answers",
  questions: "Questions you can ask",

  first: {
    title: "What should your phone do for you?",
    text: "Say it in your own words, in Hindi or English. You get the call to read, and nothing starts until you publish it.",
    starts: "Or start from one of these",
    examples: [
      { name: "Take orders", text: "Shops call to order. Note it and let me approve." },
      { name: "Restock", text: "Call the shops on my list and ask what is running low." },
      { name: "Feedback", text: "Ask customers how they like our washing powder." },
    ],
    back: "What you get back",
    sample: {
      label: "Sample call",
      who: "The caller said",
      words: "नहीं, चार पीस कर दो। परसों तक चाहिए।",
      value: "4 pieces of soap",
      note: "Each value has the caller’s own words behind it.",
    },
  },

  welcome: {
    title: "What can I do for you?",
    text: "Ask about your calls, or say what should happen next. Nothing is called, published or approved without your click.",
    /** Before the first call there is nothing to ask about. The first one is for an owner. */
    beforeCalls: [
      "Call the shops on my list and ask what is running low",
      "What can you do for me?",
    ],
    ready: ["Which requests wait for me?", "What is in stock?", "How were the last 7 days?"],
  },

  composer: {
    label: "Message to the assistant",
    placeholder: "Ask, or say what to do",
    firstPlaceholder: "Tell me about your business, and what your phone should do",
    send: "Send",
    attach: "Attach a list of contacts or products, as Excel, CSV or PDF",
    attachText: "Add Excel, CSV or PDF",
    drop: "Drop the file here",
    elsewhere: "Another chat is waiting for its answer.",
    left: (count: number) => `${counted(count, "character", "characters")} left`,
  },

  upload: {
    /** Sent with a file when nobody wrote anything. */
    message: "Please read this list.",
    what: "What is in it?",
    kinds: fileKinds,
    remove: (name: string) => `Remove ${name}`,
    titleOf: (name: string) => `Check ${name}`,
    lost: (name: string) =>
      `This page was loaded again since, so it no longer has ${name}. Choose the file again.`,
    imported: "The rows are saved.",
    saved: {
      contacts: (count: number) => counted(count, "contact", "contacts"),
      products: (count: number) => counted(count, "product", "products"),
    } satisfies Record<FileKind, (count: number) => string>,
    from: (name: string) => `saved from ${name}`,
    savedOnly: "saved",
    leftOut: (count: number) => `, ${count} left out`,
  },

  draft: {
    saysFirst: "Says first",
    noticeIsFixed: "The first line is fixed. Every call starts with it.",
    noticeComesFirst: "Before this, every call says that it is an AI and that it is recorded.",
    asks: "Asks",
    then: "Then",
    prepares: (action: string, approver: string) =>
      `${action} is prepared. ${approver} approves it.`,
    noActions: "Nothing. It only collects answers.",
    handsOver: "Hands over",
    problems: "Look at this before you save",
    isNew: "Not saved",
    isSaved: "Not published",
    notPublished: "Not published",
    save: "Save draft",
    notSaved: "Nothing is saved yet.",
    ownerOnly: "Only an owner can save and publish it.",
    saved: (version: number) => `Saved as version ${version}. No call uses it until you publish.`,
    untilPublished: "No call uses it until you publish.",
    changed: "This playbook has changed since.",
    replaced: "A newer draft is further down.",
    edit: "Edit",
    publish: (version: number) => `Publish version ${version}`,
    published: (name: string, version: number) => `${name} published, version ${version}`,
    open: "Open the playbook",
    savedDone: "Draft saved.",
    publishedDone: "The playbook is published.",
  },

  cards: {
    publishChanged: "It has changed since, so this can no longer publish it. Open it first.",
    startTest: "Open the test call",
    testNote: "The call uses paid voice credits. It starts only when you press the button there.",
    readBefore: "You see each one again before you decide.",
    approve: (count: number) => `Check and approve ${count}`,
    decline: (count: number) => `Check and decline ${count}`,
    oneByOne: "Go through them",
    decided: (count: number) => (count === 1 ? "Request decided" : `${count} requests decided`),
    decidedDone: "Your decision is saved.",
    stop: "Stop contacting",
    stopNote: "They are not called or messaged again.",
    stopped: (count: number) => `${people(count)} not contacted any more`,
    stoppedDone: "They will not be contacted again.",
    noneFound: "These contacts no longer exist.",
    requestsGone: "These requests no longer exist.",
    openRun: "Open the calls",
    runNote: "You can stop them there. Calls that have started go on.",
    invite: "Open Team",
    inviteNote: "You enter the email address there.",
    download: "Download Excel",
    open: "Open",
    plan: {
      cost: (amount: string) => `At most ${amount}.`,
      more: (count: number) => `and ${count} more`,
      nobodyLeftOut: "Nobody. All of them agreed to AI calls.",
      nothingYet: "You confirm once more before anything starts.",
      launched: "Calls created:",
      toPeople: (playbook: string, count: number) => `${playbook} to ${people(count)}`,
    },
  },

  setup: {
    title: "First steps",
    done: "Done",
    toDo: "To do",
    next: "Next",
    failed: "Your first steps could not be loaded. You can still use the chat.",
    steps,
    launchText: "Call everyone who agreed to be called.",
  },

  /** What is going on, beside the conversation. */
  now: {
    label: "What is going on",
    waiting: (count: number) => counted(count, "request waits", "requests wait"),
    nothingWaits: "Nothing waits for you",
    openAll: "Open all",
    orders: "Orders to finish",
    openOrders: "Orders",
    lateOrders: "late",
    dueToday: "due today",
    toPrepare: "to prepare",
    readyOrders: "ready to hand over",
    today: "Today",
    dashboard: "Dashboard",
    completed: (calls: number) => `of ${counted(calls, "call", "calls")} completed`,
    notReached: "not reached",
    noCalls: "No calls yet today.",
    runningOut: "Running out",
    stock: "Stock",
    daysLeft: (days: number) =>
      days === 0 ? "less than a day left" : `about ${counted(days, "day", "days")} left`,
    emptyProducts: (count: number) =>
      count === 1 ? "product has none left" : "products have none left",
  },
};
