import type { Spec } from "./draft.ts";

interface OpeningWordsProps {
  spec: Spec;
  /** The whole opening as it is spoken, with the notice that nobody can remove. */
  spoken: string;
}

/** The first words of a call, in the dark strip that always means a voice. */
export function OpeningWords({ spec, spoken }: OpeningWordsProps) {
  const isSplit = spoken.endsWith(spec.opening);
  const notice = isSplit ? spoken.slice(0, -spec.opening.length).trim() : "";
  return (
    <blockquote
      lang={spec.languages[0]}
      className="grid gap-1.5 rounded-xl bg-night px-4.5 py-4 wrap-anywhere text-white"
    >
      {notice && <p className="text-[0.9375rem] text-night-soft">{notice}</p>}
      <p className="text-lg leading-relaxed">{isSplit ? spec.opening : spoken}</p>
    </blockquote>
  );
}
