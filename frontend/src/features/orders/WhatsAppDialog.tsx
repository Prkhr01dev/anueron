import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { afterDrawing } from "../../app/announce.ts";
import { Button } from "../../components/Button.tsx";
import { Dialog } from "../../components/Dialog.tsx";
import { Icon } from "../../components/Icon.tsx";
import { Notice } from "../../components/Notice.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import type { MessageLanguage } from "../../strings/bills.ts";
import { strings } from "../../strings/index.ts";
import { whatsAppAddress, whatsAppText } from "./whatsAppText.ts";

const { whatsApp: words } = strings.bills;
const LANGUAGES = (["en", "hi"] as const).map((value) => ({
  value,
  label: words.languages[value],
}));

interface WhatsAppDialogProps {
  bill: Schemas["BillDetail"];
  onClose: () => void;
}

/** Shows the text, then opens the person's own WhatsApp with it. Nothing is sent or saved here. */
export function WhatsAppDialog({ bill, onClose }: WhatsAppDialogProps) {
  const [language, setLanguage] = useState<MessageLanguage>("en");
  const [copied, setCopied] = useState<{ text: string; isDone: boolean } | null>(null);
  const text = whatsAppText(bill, language);
  const copy = copied?.text === text ? copied : null;
  async function copyText() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied({ text, isDone: true });
    } catch {
      setCopied({ text, isDone: false });
    }
  }
  return (
    <Dialog title={words.title} onClose={onClose}>
      <div className="stack">
        <Segmented
          label={words.language}
          options={LANGUAGES}
          value={language}
          onChange={setLanguage}
        />
        {/* It scrolls, so the keyboard must reach it. */}
        <p
          className="message-text"
          lang={language}
          tabIndex={0}
          role="region"
          aria-label={words.title}
        >
          {text}
        </p>
        <Button look="bare" onClick={() => void copyText()}>
          <Icon name={copy?.isDone ? "check" : "copy"} look="small" />
          {copy?.isDone ? words.copied : words.copy}
        </Button>
        <p role="status" className={copy && !copy.isDone ? undefined : "visually-hidden"}>
          {copy && (copy.isDone ? words.copied : words.copyFailed)}
        </p>
        <p>{words.explanation}</p>
        <Notice>{words.attach}</Notice>
        <div className="actions">
          <Button onClick={onClose}>{strings.common.cancel}</Button>
          <a
            className="button dark"
            href={whatsAppAddress(text)}
            target="_blank"
            rel="noopener noreferrer"
            // After the browser has followed the link.
            onClick={() => afterDrawing(onClose)}
          >
            {words.open}
          </a>
        </div>
      </div>
    </Dialog>
  );
}
