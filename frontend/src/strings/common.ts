export const common = {
  product: "Anueron",
  loading: "Loading",
  tryAgain: "Try again",
  showMore: "Show more",
  all: "All",
  cancel: "Cancel",
  back: "Back",
  close: "Close",
  position: "Position",
};

export const day = {
  previous: "Previous day",
  next: "Next day",
  choose: "Choose a day",
};

export const errors = {
  noAnswer: "The server did not answer. Check your connection and try again.",
  changeUnknown:
    "The server did not answer, so this may or may not have been saved. Reload the page to check before you try again.",
  unreadable: "The server gave an answer that could not be read. Try again in a moment.",
  unexpected: "Something went wrong on this page. Reload it and try again.",
  reference: (requestId: string) => `Request ID: ${requestId}`,
};

export const shell = {
  skip: "Skip to content",
  sections: "Sections",
  more: "More",
  waiting: "waiting",
  // The label PRD section 9 asks for wherever results appear.
  simulated: "Simulated respondents",
  notFound: { title: "Page not found", text: "Check the address, or choose a section." },
  leaveTitle: "Leave without saving?",
  leaveText: "Your changes on this page are not saved. They are lost if you leave.",
  leave: "Leave without saving",
  notAllowed: { title: "Not available", text: "Your role does not include this page." },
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

export const references = {
  product: "Product",
};

function rows(count: number): string {
  return count === 1 ? "1 row" : `${count} rows`;
}

export const csv = {
  steps: ["Choose a file", "Check rows", "Finish"],
  drop: "Drop a CSV file here",
  choose: "Choose a file",
  replace: "Replace file",
  notCsv: "That is not a CSV file. In Excel or Sheets, save it as CSV and choose it again.",
  checking: "Checking the file",
  check: "Check the file",
  import: (count: number) => `Import ${rows(count)}`,
  ready: "Ready",
  needsFix: "Need a fix",
  nothingSaved: "Nothing is saved yet.",
  done: (count: number) => `${rows(count)} imported.`,
  skipped: (count: number) => `${rows(count)} left out.`,
  problems: "Rows that need a fix",
  row: "Row",
  problem: "What to fix",
  fixNote: "Fix these in your file and choose it again, or import the rest without them.",
  startAgain: "Import another file",
};
