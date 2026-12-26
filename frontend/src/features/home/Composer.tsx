import type { RefObject } from "react";
import { Button } from "../../components/Button.tsx";
import { FILE_TYPES } from "../../components/fileImport/file.ts";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import { canSend, sendsMessage, type Attached } from "./chat.ts";
import type { ChatControls } from "./useChat.ts";

const { composer, upload } = strings.home;

/** The server refuses a longer message. */
const LONGEST = 2000;
const WARN_BELOW = 200;
const KINDS = ["contacts", "products"] as const;

interface ComposerProps {
  chat: ChatControls;
  box: RefObject<HTMLTextAreaElement | null>;
  picker: RefObject<HTMLInputElement | null>;
  /** On the first visit it is the page's main thing. */
  isFirst: boolean;
  onSend: () => void;
  /** Without it there is no button: only an owner may import. */
  onFile?: ((file: File) => void) | undefined;
}

export function Composer({ chat, box, picker, isFirst, onSend, onFile }: ComposerProps) {
  const { draft, attached, error, sending, isBusyElsewhere, isOpening } = chat;
  const left = LONGEST - draft.length;
  return (
    <form
      className={isFirst ? "composer first-composer" : "composer"}
      onSubmit={(event) => {
        event.preventDefault();
        onSend();
        box.current?.focus();
      }}
    >
      <ErrorNotice error={error} />
      <div className={sending === null ? "composer-box" : "composer-box working"}>
        {attached && <FileLine attached={attached} onChange={chat.attach} />}
        <textarea
          ref={box}
          rows={isFirst ? 2 : 1}
          aria-label={composer.label}
          placeholder={isFirst ? composer.firstPlaceholder : composer.placeholder}
          maxLength={LONGEST}
          enterKeyHint="send"
          value={draft}
          onChange={({ target }) => chat.type(target.value)}
          onKeyDown={(event) => {
            const { key, shiftKey, nativeEvent } = event;
            // eslint-disable-next-line @typescript-eslint/no-deprecated -- Safari has nothing else
            const { isComposing, keyCode } = nativeEvent;
            if (!sendsMessage({ key, shiftKey, keyCode, isComposing })) return;
            event.preventDefault();
            onSend();
          }}
        />
        <div className="composer-row">
          {onFile && (
            <label
              className={isFirst ? "button bare file-button" : "button bare icon-only file-button"}
              title={composer.attach}
            >
              <Icon name="attach" />
              {isFirst && <span aria-hidden="true">{composer.attachText}</span>}
              <input
                ref={picker}
                type="file"
                className="visually-hidden"
                aria-label={composer.attach}
                accept={FILE_TYPES.join(",")}
                onChange={({ currentTarget }) => {
                  const file = currentTarget.files?.[0];
                  // So that the same file, once it is fixed, still counts as a change.
                  currentTarget.value = "";
                  if (file) onFile(file);
                }}
              />
            </label>
          )}
          <p className="muted small" role="status">
            {isBusyElsewhere ? composer.elsewhere : left < WARN_BELOW && composer.left(left)}
          </p>
          <Button
            type="submit"
            look="dark"
            isIcon
            isBusy={sending !== null || isBusyElsewhere || isOpening || !canSend(chat)}
            aria-label={composer.send}
          >
            <Icon name="send" />
          </Button>
        </div>
      </div>
    </form>
  );
}

interface FileLineProps {
  attached: Attached;
  onChange: (attached: Attached | null) => void;
}

/** The file that goes with the message. A person says what it holds. */
function FileLine({ attached, onChange }: FileLineProps) {
  const { file, kind } = attached;
  return (
    <div className="composer-file">
      <Icon name="file" look="small" />
      <strong className="cut">{file.name}</strong>
      <fieldset>
        <legend className={kind ? "visually-hidden" : undefined}>{upload.what}</legend>
        {KINDS.map((each) => (
          <label key={each}>
            <input
              type="radio"
              name="file-kind"
              checked={kind === each}
              onChange={() => onChange({ file, kind: each })}
            />
            {upload.kinds[each]}
          </label>
        ))}
      </fieldset>
      <Button
        look="bare"
        size="small"
        isIcon
        aria-label={upload.remove(file.name)}
        onClick={() => onChange(null)}
      >
        <Icon name="close" look="small" />
      </Button>
    </div>
  );
}
