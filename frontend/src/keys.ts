/** `value` when it is one of the names' keys. An address can hold anything. */
export function knownKey<Key extends string>(
  names: Record<Key, unknown>,
  value: string,
): Key | null {
  return Object.hasOwn(names, value) ? (value as Key) : null;
}
