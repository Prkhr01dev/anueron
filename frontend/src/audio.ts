/** Call this when a player starts, so two recordings never talk over each other. */
export function pauseOthers(playing: HTMLMediaElement): void {
  for (const audio of document.querySelectorAll("audio")) {
    if (audio !== playing) audio.pause();
  }
}
