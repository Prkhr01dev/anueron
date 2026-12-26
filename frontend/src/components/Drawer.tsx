import type { ComponentProps } from "react";
import { Dialog } from "./Dialog.tsx";

/** A dialog at the side, for reading one row while its list stays in place. */
export function Drawer(props: Omit<ComponentProps<typeof Dialog>, "look">) {
  return <Dialog look="drawer" {...props} />;
}
