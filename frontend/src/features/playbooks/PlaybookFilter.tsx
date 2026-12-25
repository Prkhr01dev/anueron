import { useQuery } from "@tanstack/react-query";
import { StatusFilter } from "../../components/StatusFilter.tsx";
import { strings } from "../../strings/index.ts";
import { playbooksQuery } from "./queries.ts";

interface PlaybookFilterProps {
  /** A playbook's ID, or "" for all. */
  value: string;
  onChange: (id: string) => void;
}

export function PlaybookFilter({ value, onChange }: PlaybookFilterProps) {
  const { data = [] } = useQuery(playbooksQuery);
  const names = Object.fromEntries(data.map(({ id, name }) => [id, name]));
  // Never "All" while a filter is on, even before the names have arrived.
  if (value) names[value] ??= strings.playbooks.chosen;
  return (
    <StatusFilter
      label={strings.playbooks.filter}
      names={names}
      value={value}
      onChange={onChange}
    />
  );
}
