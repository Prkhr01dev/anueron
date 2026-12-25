import { useLayoutEffect, useRef, type ReactNode } from "react";
import { cameFromLink, Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";
import { Icon } from "./Icon.tsx";

interface PageProps {
  title: string;
  intro?: ReactNode;
  back?: { href: string; label: string };
  /** Beside the title: a status or the page's main link. */
  aside?: ReactNode;
  children?: ReactNode;
}

/** Every screen's frame. It names the tab, and moves the focus so screen readers hear the change. */
export function Page({ title, intro, back, aside, children }: PageProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  // Before any effect that scrolls to a part of the page.
  useLayoutEffect(() => {
    if (!cameFromLink()) return;
    window.scrollTo(0, 0);
    heading.current?.focus({ preventScroll: true });
  }, []);
  return (
    <div className="page">
      <title>{`${title} · ${strings.common.product}`}</title>
      <header className="page-header">
        {back && (
          <Link className="back" href={back.href}>
            <Icon name="back" />
            {back.label}
          </Link>
        )}
        <div className="page-title">
          <h1 ref={heading} tabIndex={-1}>
            {title}
          </h1>
          {aside}
        </div>
        {intro && <p className="muted">{intro}</p>}
      </header>
      {children}
    </div>
  );
}
