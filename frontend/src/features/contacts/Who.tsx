import type { ReactNode } from "react";
import { PlainText } from "../../components/PlainText.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";

interface WhoProps {
  /** Or the server's words for a number, where nobody knows the name. */
  name: string;
  /** A second line, such as the kind of person. */
  children?: ReactNode;
}

/** A person at the start of a row of a table. */
export function Who({ name, children }: WhoProps) {
  return (
    <span className="who">
      <Avatar name={name} size="row" />
      <span>
        <PlainText text={name} />
        {children && <span className="who-sub">{children}</span>}
      </span>
    </span>
  );
}
