import { Avatar as AvatarPrimitive } from "@base-ui/react/avatar";
import { Icon } from "../Icon.tsx";
import { initialsOf, isUnnamed } from "../initials.ts";
import { cn } from "./cn.ts";

const SIZES = {
  small: "size-6 text-xs",
  row: "size-9 text-sm",
  default: "size-10 text-base",
  lg: "size-16 text-2xl font-heading font-normal",
} as const;

interface AvatarProps {
  /** A name, an email, or the number they are known by. It always stands beside this too. */
  name: string;
  size?: keyof typeof SIZES;
  /** For someone who is not in yet, or no longer. */
  isPale?: boolean;
}

/** Round, for a person. Dashed around an icon while nobody knows the name. */
export function Avatar({ name, size = "default", isPale = false }: AvatarProps) {
  const hasName = !isUnnamed(name);
  return (
    <AvatarPrimitive.Root
      className={cn(
        "relative inline-flex shrink-0 items-center justify-center rounded-full font-semibold select-none",
        SIZES[size],
        isPale || !hasName
          ? "border-[1.5px] border-dashed border-edge text-faint"
          : "bg-info text-info-foreground",
      )}
      data-slot="avatar"
      aria-hidden="true"
    >
      <AvatarPrimitive.Fallback className="leading-none">
        {(hasName && initialsOf(name)) || <Icon name="contacts" look="small" />}
      </AvatarPrimitive.Fallback>
    </AvatarPrimitive.Root>
  );
}
