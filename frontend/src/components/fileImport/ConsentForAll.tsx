import { todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { Button } from "../Button.tsx";
import { TextField } from "../Field.tsx";
import type { Consent } from "./plan.ts";

const { files } = strings;

interface ConsentForAllProps {
  /** Names of the columns that were not used: one of them may be about consent. */
  unused: readonly string[];
  /** The one whose name sounds like it. */
  maybe: string | null;
  onChooseColumn: () => void;
  consent: Consent;
  onChange: (consent: Consent) => void;
}

/** A person's own statement about everyone in the file. Nothing is ticked beforehand. */
export function ConsentForAll({
  unused,
  maybe,
  onChooseColumn,
  consent,
  onChange,
}: ConsentForAllProps) {
  const isGiven = consent.calls || consent.whatsapp;
  return (
    <fieldset className="field-group">
      <legend>{files.consent}</legend>
      <div className="setting">
        <p className="muted small">
          {maybe !== null
            ? files.consentMaybe(maybe)
            : unused.length > 0
              ? files.consentUnused(unused)
              : files.consentNone}{" "}
          {files.consentEffect}
        </p>
        {unused.length > 0 && <Button onClick={onChooseColumn}>{files.chooseColumn}</Button>}
      </div>
      <div>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={consent.calls}
            onChange={() => onChange({ ...consent, calls: !consent.calls })}
          />
          {files.consentCalls}
        </label>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={consent.whatsapp}
            onChange={() => onChange({ ...consent, whatsapp: !consent.whatsapp })}
          />
          {files.consentWhatsapp}
        </label>
      </div>
      {isGiven && (
        <div className="field-row">
          <TextField
            label={files.consentDate}
            type="date"
            max={todayInIndia()}
            value={consent.date}
            onChange={(date) => onChange({ ...consent, date })}
          />
          <TextField
            label={files.consentMethod}
            hint={files.consentMethodHint}
            maxLength={200}
            value={consent.method}
            onChange={(method) => onChange({ ...consent, method })}
          />
        </div>
      )}
    </fieldset>
  );
}
