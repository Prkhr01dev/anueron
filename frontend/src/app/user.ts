import { createContext, useContext } from "react";
import type { User } from "../api/client.ts";

export const UserContext = createContext<User | null>(null);

/** The signed-in person. Only screens inside the shell can ask. */
export function useUser(): User {
  const user = useContext(UserContext);
  if (!user) throw new Error("useUser needs a signed-in person");
  return user;
}
