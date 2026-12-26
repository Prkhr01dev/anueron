import { useMutation } from "@tanstack/react-query";
import { useRef } from "react";

interface Submission<Input, Output> {
  send: (input: Input) => Promise<Output>;
  /** With what was sent, because the page can show something else by the time of the answer. */
  onSuccess?: (output: Output, input: Input) => unknown;
  onError?: (error: Error, input: Input) => unknown;
}

/** One action at a time: a second click does nothing until the first has an answer. */
export function useSubmit<Output, Input = void>({
  send,
  onSuccess,
  onError,
}: Submission<Input, Output>) {
  const isSending = useRef(false);
  const mutation = useMutation<Output, Error, Input>({
    mutationFn: send,
    onSuccess: (output, input) => onSuccess?.(output, input),
    onError: (error, input) => onError?.(error, input),
    onSettled: () => {
      isSending.current = false;
    },
  });

  function submit(input: Input): void {
    if (isSending.current) return;
    isSending.current = true;
    mutation.mutate(input);
  }

  return { submit, isBusy: mutation.isPending, error: mutation.error };
}
