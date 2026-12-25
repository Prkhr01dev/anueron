import { useState } from "react";
import { dayFrom } from "../json.ts";

/**
 * Keeps what people type into a date field. A year is a real date after its first digit, such as
 * 0002, so only a day that the app accepts goes to `onChange`. "" means the field is empty.
 */
export function useTypedDay(value: string, onChange: (day: string) => void) {
  const [text, setText] = useState(value);
  const [given, setGiven] = useState(value);
  if (value !== given) {
    setGiven(value);
    setText(value);
  }
  return {
    text,
    type: (typed: string) => {
      setText(typed);
      if (typed === "" || dayFrom(typed)) onChange(typed);
    },
    reset: () => setText(value),
  };
}
