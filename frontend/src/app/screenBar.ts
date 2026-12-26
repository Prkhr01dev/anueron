import { createContext } from "react";

/** The bar over every screen. `Page` draws the screen's name in it. Null when signed out. */
export const ScreenBar = createContext<HTMLElement | null>(null);
