/** Small choices kept on this device. Without storage, such as in a private window, they last until a reload. */
const held = new Map<string, string>();

export function remember(name: string, value: string): void {
  held.set(name, value);
  try {
    localStorage.setItem(`anueron.${name}`, value);
  } catch {
    // The value above still counts for this visit.
  }
}

export function remembered(name: string): string | null {
  try {
    return localStorage.getItem(`anueron.${name}`) ?? held.get(name) ?? null;
  } catch {
    return held.get(name) ?? null;
  }
}
