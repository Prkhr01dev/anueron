import { Avatar as AvatarPrimitive } from "@base-ui/react/avatar";
import { Icon } from "../Icon.tsx";
import { initialsOf } from "../initials.ts";
import { cn } from "./cn.ts";

const SIZES = {
  default: "size-10 text-base",
  lg: "size-16 text-2xl font-heading font-normal",
} as const;

interface AvatarProps {
  /** A name, or an email while there is none. It always stands beside this too. */
  name: string;
  size?: keyof typeof SIZES;
  /** For someone who is not in yet, or no longer. */
  isPale?: boolean;
}

export function Avatar({ name, size = "default", isPale = false }: AvatarProps) {
  return (
    <AvatarPrimitive.Root
      className={cn(
        "relative inline-flex shrink-0 items-center justify-center rounded-full font-semibold select-none",
        SIZES[size],
        isPale
          ? "border-[1.5px] border-dashed border-edge text-faint"
          : "bg-info text-info-foreground",
      )}
      data-slot="avatar"
      aria-hidden="true"
    >
      <AvatarPrimitive.Fallback className="leading-none">
        {initialsOf(name) || <Icon name="contacts" />}
      </AvatarPrimitive.Fallback>
    </AvatarPrimitive.Root>
  );
}
