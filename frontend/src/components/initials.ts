const letters = new Intl.Segmenter("hi", { granularity: "grapheme" });

function firstLetter(word: string): string {
  // Only a letter, with its marks: "(" or "." says nothing about anyone.
  const found = [...letters.segment(word)].find(({ segment }) => /^\p{L}/u.test(segment));
  return found?.segment.toLocaleUpperCase("en-IN") ?? "";
}

/**
 * "AS" from Asha Stores, "A" from asha@example.com. One letter for a name in Hindi, where two
 * syllables beside each other would read as a word.
 */
export function initialsOf(name: string): string {
  const words = (name.includes("@") ? name.slice(0, name.indexOf("@")) : name)
    .split(/\s+/)
    .map(firstLetter)
    .filter(Boolean);
  const first = words[0] ?? "";
  const last = words.at(-1) ?? "";
  return words.length > 1 && /^[A-Z]$/.test(first) && /^[A-Z]$/.test(last) ? first + last : first;
}
