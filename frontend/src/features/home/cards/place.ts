import { createContext, useContext } from "react";

/** Where a card stands in the conversation, and how it says that nothing is left to do in it. */
export interface CardPlace {
  /** The one that is open by itself. The others are lines. */
  isLarge: boolean;
  /** When it was suggested. */
  at: string;
  onFinished: (isFinished: boolean) => void;
}

export const CardPlaceContext = createContext<CardPlace>({
  isLarge: true,
  at: "",
  onFinished: () => undefined,
});

export function useCardPlace(): CardPlace {
  return useContext(CardPlaceContext);
}
