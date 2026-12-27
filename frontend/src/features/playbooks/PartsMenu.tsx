import { useEffect, useState } from "react";
import { cn } from "../../components/ui/cn.ts";
import { strings } from "../../strings/index.ts";

interface PartName {
  id: string;
  title: string;
}

/** Where someone is in the long form, and a way to the other parts. Only where there is room. */
export function PartsMenu({ parts }: { parts: readonly PartName[] }) {
  const current = useCurrentPart(parts);
  return (
    <nav aria-label={strings.playbooks.parts} className="sticky top-20 max-lg:hidden">
      <ul className="grid border-l">
        {parts.map(({ id, title }) => (
          <li key={id}>
            <button
              type="button"
              aria-current={id === current ? "true" : undefined}
              className={cn(
                "-ml-px flex min-h-9 w-full items-center border-l-2 border-transparent px-4 text-left transition-colors duration-150",
                id === current
                  ? "border-accent font-semibold"
                  : "text-muted-foreground hover:text-foreground",
              )}
              onClick={() => {
                const heading = document.getElementById(id);
                heading?.scrollIntoView();
                heading?.focus({ preventScroll: true });
              }}
            >
              {title}
            </button>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/** The last part whose heading has reached the upper third of the window. */
function useCurrentPart(parts: readonly PartName[]): string | undefined {
  const [current, setCurrent] = useState(parts[0]?.id);
  useEffect(() => {
    const update = () => {
      const isAtEnd =
        window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2;
      const reached = parts.filter(({ id }) => {
        const top = document.getElementById(id)?.getBoundingClientRect().top;
        return top !== undefined && top < window.innerHeight / 3;
      });
      setCurrent((isAtEnd ? parts : reached).at(-1)?.id ?? parts[0]?.id);
    };
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, [parts]);
  return current;
}
