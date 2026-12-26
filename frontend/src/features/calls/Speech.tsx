import type { ReactNode } from "react";

interface SpeechProps {
  isAgent: boolean;
  speaker: string;
  time?: ReactNode;
  text: string;
}

/** One thing somebody said. The speaker is named, not only coloured. */
export function Speech({ isAgent, speaker, time, text }: SpeechProps) {
  return (
    <span className={isAgent ? "speech agent" : "speech"}>
      <span className="speech-head">
        <span>{speaker}</span>
        {time && <span className="speech-time">{time}</span>}
      </span>
      <span className="words">{text}</span>
    </span>
  );
}
