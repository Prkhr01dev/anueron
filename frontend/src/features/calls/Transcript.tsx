import { useEffect, useRef } from "react";
import type { Schemas } from "../../api/client.ts";
import { Icon } from "../../components/Icon.tsx";
import { formatPosition } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { Speech } from "./Speech.tsx";

const { calls } = strings;

interface TranscriptProps {
  lines: Schemas["TranscriptLine"][];
  /** The line that a link pointed to. */
  linkedLine: string;
  /** Left out when this person may not hear the recording. */
  onPlay: ((ms: number) => void) | undefined;
}

export function Transcript({ lines, linkedLine, onPlay }: TranscriptProps) {
  const linked = useRef<HTMLLIElement>(null);
  useEffect(() => {
    linked.current?.scrollIntoView({ block: "center" });
  }, [linkedLine]);
  return (
    <>
      {onPlay && <p className="muted">{calls.transcriptHint}</p>}
      <ol className="speech-list">
        {lines.map(({ id, speaker, text, start_ms }) => {
          const isLinked = id === linkedLine;
          const speech = (
            <Speech
              isAgent={speaker === "agent"}
              speaker={calls.speakers[speaker]}
              time={
                <>
                  {onPlay && <Icon name="play" />}
                  {formatPosition(start_ms)}
                </>
              }
              text={text}
            />
          );
          return (
            <li key={id} ref={isLinked ? linked : undefined} aria-current={isLinked || undefined}>
              {onPlay ? (
                <button type="button" className="speech-button" onClick={() => onPlay(start_ms)}>
                  {speech}
                </button>
              ) : (
                speech
              )}
            </li>
          );
        })}
      </ol>
    </>
  );
}
