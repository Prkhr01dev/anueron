import type { ReactNode } from "react";
import { formatPosition } from "../format.ts";
import { strings } from "../strings/index.ts";
import { Icon } from "./Icon.tsx";

interface PlayerProps {
  /** Says what the round button does now, and to which sound. */
  label: string;
  isPlaying: boolean;
  isBusy?: boolean;
  onToggle: () => void;
  /** Both in milliseconds. The length is null until it is known. */
  position: number;
  length: number | null;
  /** "pause" when it goes on from the same place. */
  stopIcon?: "pause" | "stop";
  /** Lets people choose a place in the sound. */
  onSeek?: (position: number) => void;
  /** The words, under the progress. */
  children?: ReactNode;
}

/** A round button with the progress beside it. The bars only show progress, not the sound. */
export function Player({
  label,
  isPlaying,
  isBusy = false,
  onToggle,
  position,
  length,
  stopIcon = "stop",
  onSeek,
  children,
}: PlayerProps) {
  return (
    <div className="player">
      <button
        type="button"
        className="play"
        aria-label={label}
        aria-disabled={isBusy || undefined}
        onClick={() => {
          if (!isBusy) onToggle();
        }}
      >
        <Icon name={isPlaying ? stopIcon : "play"} />
      </button>
      <div className="player-main">
        <div className="player-line">
          <div className="player-track">
            <progress className="bars" max={length ?? 1} value={position} aria-hidden="true" />
            {onSeek && length !== null && (
              <input
                type="range"
                aria-label={strings.common.position}
                aria-valuetext={formatPosition(position)}
                max={Math.round(length)}
                step={1000}
                value={Math.round(position)}
                onChange={({ target }) => onSeek(target.valueAsNumber)}
              />
            )}
          </div>
          {length !== null && (
            <span className="muted small">
              {formatPosition(position)} / {formatPosition(length)}
            </span>
          )}
        </div>
        {children}
      </div>
    </div>
  );
}
