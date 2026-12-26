/** What a key does, by its name: "j", "[", " " or "ArrowDown". "g h" is one key after another. */
export type Keys = Readonly<Record<string, () => void>>;

const PAIR_MS = 900;

/** Only the parts of a key press that decide what it means. */
export interface Press {
  key: string;
  at: number;
  hasModifier: boolean;
  hasShift: boolean;
}

/**
 * Finds the action for each press. The layer that came last answers first, so a dialog's keys come
 * before those of the page behind it.
 */
export function createKeyReader(layers: readonly { current: Keys }[]) {
  let first: { key: string; at: number } | null = null;

  function find(name: string): (() => void) | undefined {
    return layers.findLast(({ current }) => Object.hasOwn(current, name))?.current[name];
  }

  return ({ key, at, hasModifier, hasShift }: Press): (() => void) | undefined => {
    const before = first;
    first = null;
    // Shift is needed to type "?", but Shift and a letter is no shortcut of ours.
    if (hasModifier || (hasShift && /^\p{L}$/u.test(key))) return undefined;
    const name = key.length === 1 ? key.toLowerCase() : key;
    const pair = before && at - before.at < PAIR_MS ? find(`${before.key} ${name}`) : undefined;
    if (pair) return pair;
    const startsPair = layers.some(({ current }) =>
      Object.keys(current).some((each) => each.startsWith(`${name} `) && each !== " "),
    );
    if (startsPair) {
      first = { key: name, at };
      return undefined;
    }
    return find(name);
  };
}
