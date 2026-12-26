import type { ReactNode } from "react";
import { ErrorNotice } from "./Notice.tsx";

interface FormProps {
  error: Error | null;
  onSubmit: () => void;
  children: ReactNode;
}

/** The browser checks the fields first. The server's answer, if it refuses, shows on top. */
export function Form({ error, onSubmit, children }: FormProps) {
  return (
    <form
      className="stack"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <ErrorNotice error={error} />
      {children}
    </form>
  );
}
