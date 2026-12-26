import { isDay, type Json } from "../json.ts";

/**
 * Numbers as people say them. एक and दो are left out: एक also means "a", and दो also means "give",
 * so a line under them could point at a word that is not the value.
 */
const NUMBERS: Record<string, number> = {
  तीन: 3,
  चार: 4,
  पाँच: 5,
  पांच: 5,
  छह: 6,
  छः: 6,
  सात: 7,
  आठ: 8,
  नौ: 9,
  दस: 10,
  ग्यारह: 11,
  बारह: 12,
  तेरह: 13,
  चौदह: 14,
  पंद्रह: 15,
  पन्द्रह: 15,
  सोलह: 16,
  सत्रह: 17,
  अठारह: 18,
  उन्नीस: 19,
  बीस: 20,
  चौबीस: 24,
  पच्चीस: 25,
  तीस: 30,
  चालीस: 40,
  पचास: 50,
  साठ: 60,
  सौ: 100,
  three: 3,
  four: 4,
  five: 5,
  six: 6,
  seven: 7,
  eight: 8,
  nine: 9,
  ten: 10,
  eleven: 11,
  twelve: 12,
  fifteen: 15,
  twenty: 20,
  thirty: 30,
  fifty: 50,
  hundred: 100,
};
/** Beside another of these, a number is only a part of a larger one: पाँच सौ is not 5. */
const ALSO_NUMBERS = ["एक", "दो", "हज़ार", "हजार", "लाख", "डेढ़", "ढाई", "one", "two", "thousand"];

const UNITS: Record<string, readonly string[]> = {
  piece: ["पीस", "pcs"],
  packet: ["पैकेट", "पैकिट"],
  bottle: ["बोतल", "बोतलें"],
  box: ["डिब्बा", "डिब्बे", "बॉक्स"],
  bag: ["बोरी", "बैग"],
  kg: ["किलो", "किलोग्राम", "kilo"],
  litre: ["लीटर"],
};
const DATE_WORDS = ["तारीख", "तारीख़"];

const WORD = /[\p{L}\p{M}\p{N}]+/gu;

interface Word {
  text: string;
  from: number;
  to: number;
}

export interface Span {
  from: number;
  to: number;
}

/**
 * Where the value stands in the words, as digits or as the same word, with its unit after it.
 * Null when it is not there: then nothing is underlined, because a line under a word is a claim.
 */
export function findSpoken(text: string, value: Json, unit?: string | null): Span | null {
  const words = wordsOf(text);
  if (typeof value === "number") return numberIn(words, value, unitWords(unit));
  if (isDay(value)) return numberIn(words, Number(value.slice(8)), DATE_WORDS, true);
  if (typeof value !== "string") return null;
  const wanted = wordsOf(value).map((word) => word.text);
  if (wanted.length === 0) return null;
  const at = words.findIndex((_, start) =>
    wanted.every((each, index) => words[start + index]?.text === each),
  );
  const first = words[at];
  const last = words[at + wanted.length - 1];
  return first && last ? { from: first.from, to: last.to } : null;
}

function wordsOf(text: string): Word[] {
  return Array.from(text.matchAll(WORD), ({ 0: word, index }) => ({
    text: word.toLowerCase(),
    from: index,
    to: index + word.length,
  }));
}

function unitWords(unit: string | null | undefined): readonly string[] {
  if (!unit) return [];
  const name = unit.toLowerCase();
  return [name, `${name}s`, ...(UNITS[name] ?? [])];
}

/** The last place, because a caller who changes a number says the right one last. */
function numberIn(
  words: readonly Word[],
  value: number,
  after: readonly string[],
  needsAfter = false,
): Span | null {
  const at = words.findLastIndex((word, index) => {
    if (numberOf(word.text) !== value) return false;
    if (isNumber(words[index - 1]) || isNumber(words[index + 1])) return false;
    return !needsAfter || after.includes(words[index + 1]?.text ?? "");
  });
  const found = words[at];
  if (!found) return null;
  const next = words[at + 1];
  return { from: found.from, to: next && after.includes(next.text) ? next.to : found.to };
}

function numberOf(word: string): number | null {
  const digits = word.replace(/[०-९]/g, (digit) => String(digit.charCodeAt(0) - 0x966));
  return /^\d+$/.test(digits) ? Number(digits) : (NUMBERS[word] ?? null);
}

function isNumber(word: Word | undefined): boolean {
  return word !== undefined && (numberOf(word.text) !== null || ALSO_NUMBERS.includes(word.text));
}
