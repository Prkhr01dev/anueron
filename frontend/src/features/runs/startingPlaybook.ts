/** What a link or a hand-over names, or the only one there is. Otherwise a person chooses. */
export function startingPlaybook<Playbook extends { id: string }>(
  playbooks: readonly Playbook[],
  namedId: string,
): Playbook | undefined {
  const only = playbooks.length === 1 ? playbooks[0] : undefined;
  return playbooks.find(({ id }) => id === namedId) ?? only;
}
