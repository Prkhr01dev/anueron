import type { ComponentProps } from "react";

interface ButtonProps extends ComponentProps<"button"> {
  /** One dark button at most in each group: the main action. "danger" confirms a loss. */
  look?: "dark" | "quiet" | "danger" | "bare";
  size?: "small";
  /** Only an icon inside. Give it an `aria-label`. */
  isIcon?: boolean;
  /** Waiting for an answer. The button keeps its focus but does nothing. */
  isBusy?: boolean;
}

export function Button({
  look = "quiet",
  size,
  isIcon = false,
  isBusy = false,
  type = "button",
  onClick,
  ...props
}: ButtonProps) {
  const names = ["button", look, size && "small-button", isIcon && "icon-only"];
  return (
    <button
      className={names.filter(Boolean).join(" ")}
      type={type}
      aria-disabled={isBusy || undefined}
      onClick={(event) => {
        if (isBusy) event.preventDefault();
        else onClick?.(event);
      }}
      {...props}
    />
  );
}
