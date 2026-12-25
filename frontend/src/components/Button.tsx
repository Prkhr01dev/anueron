import type { ComponentProps } from "react";

interface ButtonProps extends ComponentProps<"button"> {
  /** One dark button at most in each group: the main action. "danger" confirms a loss. */
  look?: "dark" | "quiet" | "danger" | "bare";
  /** Round, with only an icon inside. Give it an `aria-label`. */
  isIcon?: boolean;
  /** Waiting for an answer. The button keeps its focus but does nothing. */
  isBusy?: boolean;
}

export function Button({
  look = "quiet",
  isIcon = false,
  isBusy = false,
  type = "button",
  onClick,
  ...props
}: ButtonProps) {
  return (
    <button
      className={isIcon ? `button ${look} icon-only` : `button ${look}`}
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
