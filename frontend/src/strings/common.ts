import { humanise } from "../format.ts";

export const common = {
  product: "Anueron",
  loading: "Loading",
  tryAgain: "Try again",
  all: "All",
  cancel: "Cancel",
  back: "Back",
  close: "Close",
  position: "Position",
  stepDone: "(done)",
  removeFilters: "Remove filters",
  noMatchHint: "Remove a filter, or search for something else.",
};

export const calendar = {
  title: "Choose the days",
  previous: "Previous month",
  next: "Next month",
  pickFirst: "Choose the first day.",
  pickLast: (first: string) => `First day: ${first}. Now choose the last day.`,
  chosen: (days: string, count: number) => `${days}, ${count === 1 ? "1 day" : `${count} days`}`,
  limit: (count: number) => `At most ${count} days`,
  show: "Show",
  isFirst: "first day",
  isLast: "last day",
};

export const charts = {
  showTable: "Show as table",
  keys: "Use the left and right arrow keys to go from bar to bar, and Enter to open its calls.",
  day: (date: string, numbers: string) => `${date}: ${numbers}`,
  dayColumn: "Day",
  weekFrom: (day: string) => `Week from ${day}`,
  tapAgain: "Tap again to open its calls.",
};

export const errors = {
  noAnswer: "The server did not answer. Check your connection and try again.",
  notHere: "This page could not be found. The link may be wrong, or what it showed was deleted.",
  missing: (name: string) => `${name} not found`,
  toList: (label: string) => `Go to ${label}`,
  mayBeDeleted: "The link may be wrong, or it was deleted.",
  changeUnknown:
    "The server did not answer, so this may or may not have been saved. Reload the page to check before you try again.",
  unreadable: "The server gave an answer that could not be read. Try again in a moment.",
  unexpected: "Something went wrong on this page. Reload it and try again.",
  reference: (requestId: string) => `Request ID: ${requestId}`,
};

export const shell = {
  skip: "Skip to content",
  sections: "Sections",
  groups: { work: "Work", records: "Records", setUp: "Set up" },
  menu: "Wide menu",
  more: "More",
  waiting: "waiting",
  // The label PRD section 9 asks for wherever results appear.
  simulated: "Simulated respondents",
  notFound: { title: "Page not found", text: "Check the address, or choose a section." },
  goHome: "Go to Home",
  goToMenu: "Open the menu",
  leaveTitle: "Leave without saving?",
  leaveText: "Your changes on this page are not saved. They are lost if you leave.",
  leave: "Leave without saving",
  notAllowed: { title: "Not available", text: "Your role does not include this page." },
  broken: {
    title: "This page could not be shown",
    text: "Something went wrong here. What you saved is safe. Reload the page to go on.",
    reload: "Reload",
  },
};

export const json = {
  missing: "Missing",
  emptyList: "Nothing listed",
  unknown: (id: string) => `Unknown (${id})`,
  yes: "Yes",
  no: "No",
  choose: "Choose",
  item: (name: string, number: number) => `${name}, ${number}`,
  add: "Add another",
  remove: "Remove",
  removeItem: (number: number) => `Remove number ${number}`,
};

/** What an action does, by its key in a playbook. */
const actions = new Map([
  ["create_order", "Create an order"],
  ["adjust_stock", "Change stock"],
  ["log_feedback", "Save feedback"],
  ["request_callback", "Note a call back"],
]);

export function actionName(key: string): string {
  return actions.get(key) ?? humanise(key);
}

export const references = {
  product: "Product",
};
