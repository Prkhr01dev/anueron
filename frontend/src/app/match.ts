export type Params<Pattern extends string> = Pattern extends `${string}:${infer Name}/${infer Rest}`
  ? { [K in Name | keyof Params<`/${Rest}`>]: string }
  : Pattern extends `${string}:${infer Name}`
    ? { [K in Name]: string }
    : unknown;

/** The parameters when `path` fits `pattern`, such as `/calls/:id`. Otherwise null. */
export function match<Pattern extends string>(
  pattern: Pattern,
  path: string,
): Params<Pattern> | null {
  const expected = pattern.split("/");
  const actual = path.replace(/(.)\/$/, "$1").split("/");
  if (expected.length !== actual.length) return null;
  const params: Record<string, string> = {};
  for (const [index, part] of expected.entries()) {
    const given = actual[index] ?? "";
    if (part.startsWith(":")) {
      const value = decoded(given);
      if (!value) return null;
      params[part.slice(1)] = value;
    } else if (part !== given) {
      return null;
    }
  }
  return params as Params<Pattern>;
}

/** The address of a screen: `href("/calls/:id", { id })`. */
export function href<Pattern extends string>(
  pattern: Pattern,
  params: Params<Pattern> & object,
): string {
  const values = new Map<string, string>(Object.entries(params));
  return pattern.replace(/:(\w+)/g, (_, name: string) =>
    encodeURIComponent(values.get(name) ?? ""),
  );
}

function decoded(part: string): string | null {
  try {
    return decodeURIComponent(part);
  } catch {
    return null;
  }
}
