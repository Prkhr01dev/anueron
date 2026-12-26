import { useEffect, useRef, useState } from "react";
import { pauseOthers } from "../audio.ts";

/** The state of one `<audio>`. Give the element `ref={audio}` and spread `events` into it. */
export function usePlayback() {
  const audio = useRef<HTMLAudioElement>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [position, setPosition] = useState(0);
  const [length, setLength] = useState<number | null>(null);

  // Without this, the sound would go on after its page has closed.
  useEffect(() => {
    const player = audio.current;
    return () => player?.pause();
  }, []);

  function seek(ms: number): void {
    if (audio.current) audio.current.currentTime = ms / 1000;
  }

  const stopped = () => setIsPlaying(false);
  const events = {
    onPlay: ({ currentTarget }: { currentTarget: HTMLAudioElement }) => pauseOthers(currentTarget),
    onPlaying: () => setIsPlaying(true),
    onPause: stopped,
    onEnded: stopped,
    onError: stopped,
    onTimeUpdate: ({ currentTarget }: { currentTarget: HTMLAudioElement }) =>
      setPosition(currentTarget.currentTime * 1000),
    onDurationChange: ({ currentTarget }: { currentTarget: HTMLAudioElement }) =>
      setLength(Number.isFinite(currentTarget.duration) ? currentTarget.duration * 1000 : null),
  };
  return { audio, events, seek, isPlaying, position, length };
}
