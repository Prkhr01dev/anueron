/** Shared by every list: search, filters, row menus and selection. */
export const table = {
  actions: "Actions",
  menuOf: (name: string) => `Actions for ${name}`,

  pages: (label: string) => `Pages: ${label}`,
  /** "Page 2, rows 26 to 50", and "Page 2 of 4, rows 26 to 50 of 90" where the total is known. */
  page: (page: number, first: number, last: number, total?: { pages: number; rows: number }) =>
    [
      total ? `Page ${page} of ${total.pages}` : `Page ${page}`,
      (first === last ? `row ${first}` : `rows ${first} to ${last}`) +
        (total ? ` of ${total.rows}` : ""),
    ].join(", "),
  pageOnly: (page: number) => `Page ${page}`,
  previous: "Previous",
  previousPage: "Previous page",
  next: "Next",
  nextPage: "Next page",
  pageSize: "Rows on each page",

  search: "Search",
  filter: "Filter",
  filtersInUse: "Filters in use",
  removeFilter: "Remove filter",
  clearFilters: "Clear all",
  showResults: "Show results",

  pick: "Select",
  stopPicking: "Done",
  select: (name: string) => `Select ${name}`,
  selectAll: "Select all rows on this page",
  selection: "Selected rows",
  selected: (count: number) => `${count} selected`,
  onThisPage: "Only rows on this page. Another page or filter clears the selection.",
  clearSelection: "Clear selection",

  download: "Download Excel",
  downloaded: "The Excel file is in your downloads.",
  tooManyToDownload: (most: number) =>
    `Choose at most ${most} rows at a time, or use filters and download everything that matches.`,
};
