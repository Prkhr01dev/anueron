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
  /** Where the recording is, or null while it does not play. */
  playingAt: number | null;
  /** Left out when this person may not hear the recording. */
  onPlay: ((ms: number) => void) | undefined;
}

export function Transcript({ lines, linkedLine, playingAt, onPlay }: TranscriptProps) {
  const linked = useRef<HTMLLIElement>(null);
  useEffect(() => {
    linked.current?.scrollIntoView({ block: "center" });
  }, [linkedLine]);
  const heard =
    playingAt === null ? undefined : lines.findLast((line) => line.start_ms <= playingAt);
  return (
    <>
      {onPlay && <p className="muted small">{calls.transcriptHint}</p>}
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
            <li
              key={id}
              ref={isLinked ? linked : undefined}
              className={speaker === "agent" ? "agent" : undefined}
              aria-current={(heard ? id === heard.id : isLinked) || undefined}
            >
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
