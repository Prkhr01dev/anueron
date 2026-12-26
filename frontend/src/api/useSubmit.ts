import { useMutation } from "@tanstack/react-query";
import { useRef } from "react";

interface Submission<Input, Output> {
  send: (input: Input) => Promise<Output>;
  onSuccess?: (output: Output) => unknown;
  onError?: (error: Error) => unknown;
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
    onSuccess: (output) => onSuccess?.(output),
    onError: (error) => onError?.(error),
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
