import { useContext, useLayoutEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { cameFromLink, Link } from "../app/router.tsx";
import { ScreenBar } from "../app/screenBar.ts";
import { strings } from "../strings/index.ts";
import { Icon } from "./Icon.tsx";

interface PageProps {
  title: string;
  intro?: ReactNode;
  back?: { href: string; label: string };
  /** After the title in the bar: the views of this screen. */
  views?: ReactNode;
  /** At the end of the bar: filters, a status, or the page's actions. */
  aside?: ReactNode;
  /** The page itself says "Simulated respondents" beside its results, so the bar need not. */
  labelsResults?: boolean;
  /** From edge to edge, for a page that divides the room itself. */
  isFullWidth?: boolean;
  children?: ReactNode;
}

/** Every screen's frame. It names the tab, and moves the focus so screen readers hear the change. */
export function Page({
  title,
  intro,
  back,
  views,
  aside,
  labelsResults = false,
  isFullWidth = false,
  children,
}: PageProps) {
  const bar = useContext(ScreenBar);
  const heading = useRef<HTMLHeadingElement>(null);
  // Before any effect that scrolls to a part of the page.
  useLayoutEffect(() => {
    if (!cameFromLink()) return;
    window.scrollTo(0, 0);
    heading.current?.focus({ preventScroll: true });
  }, []);
  const name = (
    <h1 ref={heading} tabIndex={-1}>
      {title}
    </h1>
  );
  return (
    <>
      <title>{`${title} · ${strings.common.product}`}</title>
      {bar &&
        createPortal(
          <>
            {back && (
              <Link className="back" href={back.href}>
                <Icon name="left" />
                {back.label}
              </Link>
            )}
            {name}
            {views}
            <div className="bar-end">
              {aside && <div className="page-aside">{aside}</div>}
              {!labelsResults && <span className="simulated">{strings.shell.simulated}</span>}
            </div>
          </>,
          bar,
        )}
      <div className={isFullWidth ? "full-page" : "page"}>
        {!bar && <div className="page-title">{name}</div>}
        {intro && <p className="page-intro">{intro}</p>}
        {children}
      </div>
    </>
  );
}
