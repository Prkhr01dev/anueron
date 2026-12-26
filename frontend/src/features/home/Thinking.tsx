import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Icon } from "../../components/Icon.tsx";
import { strings } from "../../strings/index.ts";
import { progressQuery } from "./assistant.ts";
import { workSoFar } from "./chat.ts";

const { work } = strings.home;

/** Below this a count of seconds is only noise. */
const SHOW_SECONDS_FROM = 2;

/** What the assistant is doing, as the server reports it. Nothing here is made up. */
export function Thinking({ hasFile }: { hasFile: boolean }) {
  const progress = useQuery(progressQuery);
  const { done, now } = workSoFar(progress.data?.steps ?? [], hasFile);
  const seconds = useSeconds();
  return (
    <div className="thinking">
      {done.map((step) => (
        <p key={step} className="thinking-done">
          <Icon name="check" look="small" />
          {work[step].done}
        </p>
      ))}
      <div className="thinking-now">
        <span className="wave-dots" aria-hidden="true">
          {Array.from({ length: 9 }, (_, index) => (
            <i key={index} />
          ))}
        </span>
        <p className="shimmer" role="status">
          {work[now].now}
        </p>
        {seconds >= SHOW_SECONDS_FROM && <span aria-hidden="true">{work.seconds(seconds)}</span>}
      </div>
    </div>
  );
}

function useSeconds(): number {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const began = performance.now();
    const timer = setInterval(
      () => setSeconds(Math.floor((performance.now() - began) / 1000)),
      1000,
    );
    return () => clearInterval(timer);
  }, []);
  return seconds;
}
