import type { ComponentProps } from "react";

interface ButtonProps extends ComponentProps<"button"> {
  /** One dark button at most in each group: the main action. */
  look?: "dark" | "quiet";
  /** Waiting for an answer. The button keeps its focus but does nothing. */
  isBusy?: boolean;
}

export function Button({
  look = "quiet",
  isBusy = false,
  type = "button",
  onClick,
  ...props
}: ButtonProps) {
  return (
    <button
      className={`button ${look}`}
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
