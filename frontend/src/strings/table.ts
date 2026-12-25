/** Shared by every list: search, filters, row menus and selection. */
export const table = {
  actions: "Actions",
  menuOf: (name: string) => `Actions for ${name}`,
  count: (shown: number, hasMore: boolean) => (hasMore ? `First ${shown} shown` : `${shown} shown`),

  search: "Search",
  filter: "Filter",
  filtersInUse: "Filters in use",
  removeFilter: "Remove filter",
  clearFilters: "Clear all",
  showResults: "Show results",

  pick: "Select",
  stopPicking: "Done",
  select: (name: string) => `Select ${name}`,
  selectAll: "Select all rows shown",
  selection: "Selected rows",
  selected: (count: number) => `${count} selected`,
  clearSelection: "Clear selection",
};
