import { useId, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";
import { Icon, type IconName } from "./Icon.tsx";

interface MenuItemBase {
  label: string;
  icon?: IconName;
  tone?: "danger";
  /** Why it cannot be used now. The item stays listed, with this below it. */
  disabledReason?: string;
}

export type MenuItem = MenuItemBase &
  ({ href: string; onSelect?: never } | { onSelect: () => void; href?: never });

/** Three dots that open the actions of one row. A small popover, or a sheet on phones. */
export function RowMenu({ name, items }: { name: string; items: readonly MenuItem[] }) {
  const id = useId();
  const menu = useRef<HTMLDivElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  if (items.length === 0) return null;
  const label = strings.table.menuOf(name);
  return (
    <>
      <button
        type="button"
        className="dots"
        aria-label={label}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        popoverTarget={id}
        // Safari does not focus a pressed button, and the focus comes back to where it was.
        onClick={({ currentTarget }) => currentTarget.focus()}
      >
        <Icon name="dots" />
      </button>
      <div
        ref={menu}
        id={id}
        className="menu"
        popover="auto"
        role="menu"
        aria-label={label}
        onKeyDown={moveBetweenItems}
        onClick={({ target, currentTarget }) => {
          // The page may stay when a link only changes what it shows.
          if (target instanceof Element && target.closest("a")) currentTarget.hidePopover();
        }}
        onToggle={({ newState, currentTarget }) => {
          setIsOpen(newState === "open");
          if (newState === "open") itemsIn(currentTarget)[0]?.focus();
        }}
      >
        {items.map((item) => (
          <Item key={item.label} item={item} close={() => menu.current?.hidePopover()} />
        ))}
      </div>
    </>
  );
}

function Item({ item, close }: { item: MenuItem; close: () => void }) {
  const { label, icon, tone, disabledReason, href, onSelect } = item;
  const content = (
    <>
      {icon && <Icon name={icon} />}
      <span>
        {label}
        {disabledReason && <small>{disabledReason}</small>}
      </span>
    </>
  );
  const shared = { role: "menuitem", tabIndex: -1, className: tone };
  if (href !== undefined && !disabledReason) {
    return (
      <Link {...shared} href={href}>
        {content}
      </Link>
    );
  }
  return (
    <button
      {...shared}
      type="button"
      aria-disabled={disabledReason ? true : undefined}
      onClick={() => {
        if (disabledReason) return;
        // First, so the focus is back on the dots before a dialog takes it.
        close();
        onSelect?.();
      }}
    >
      {content}
    </button>
  );
}

function itemsIn(menu: HTMLElement): HTMLElement[] {
  return [...menu.querySelectorAll<HTMLElement>("[role=menuitem]")];
}

/** Escape and a click outside already close it: that is what a popover does. */
function moveBetweenItems(event: KeyboardEvent<HTMLElement>) {
  const items = itemsIn(event.currentTarget);
  const at = items.findIndex((item) => item === document.activeElement);
  const last = items.length - 1;
  const target = {
    ArrowDown: at === last ? 0 : at + 1,
    ArrowUp: at <= 0 ? last : at - 1,
    Home: 0,
    End: last,
  }[event.key];
  if (target !== undefined) {
    event.preventDefault();
    items[target]?.focus();
  } else if (event.key === "Tab") {
    event.preventDefault();
    event.currentTarget.hidePopover();
  }
}
