export const common = {
  product: "Anueron",
  loading: "Loading",
  tryAgain: "Try again",
  showMore: "Show more",
  all: "All",
  cancel: "Cancel",
  back: "Back",
  close: "Close",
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
  file: "CSV file",
  check: "Check the file",
  import: (count: number) => `Import ${rows(count)}`,
  ready: (count: number) => `${rows(count)} can be imported. Nothing is saved yet.`,
  done: (count: number) => `${rows(count)} imported.`,
  skipped: (count: number) => `${rows(count)} left out:`,
  rowError: (row: number, reason: string) => `Row ${row}: ${reason}`,
};
