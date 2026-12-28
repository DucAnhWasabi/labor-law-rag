import { useRef } from "react";
import { parseVnDate, vnDate, withSlashes } from "../date";
import { Icon } from "./Icon";

interface Props {
  text: string; // as typed
  onText: (t: string) => void;
  problem: string;
  onProblem: (p: string) => void;
}

/**
 * A text field, because the browser shows its own date field in the order of its language.
 * The calendar is still the browser's: a hidden date input behind the button.
 */
export function DateField({ text, onText, problem, onProblem }: Props) {
  const field = useRef<HTMLInputElement>(null);
  const picker = useRef<HTMLInputElement>(null);

  const check = () => {
    const r = parseVnDate(text);
    if (r.iso) onText(vnDate(r.iso));
    onProblem(r.problem ?? "");
  };
  const openCalendar = () => {
    try {
      picker.current!.showPicker();
    } catch {
      field.current!.focus(); // no calendar in this browser: typing still works
    }
  };

  return (
    <div className="field date">
      <label htmlFor="as-of">Luật áp dụng tại ngày</label>
      <div className="date-box">
        <input
          ref={field}
          id="as-of"
          type="text"
          inputMode="numeric"
          autoComplete="off"
          placeholder="dd/mm/yyyy"
          maxLength={14}
          value={text}
          aria-describedby="as-of-problem"
          aria-invalid={problem !== ""}
          onChange={(e) => {
            const { value, selectionEnd } = e.target;
            onText(selectionEnd === value.length ? withSlashes(value, text) : value);
            onProblem("");
          }}
          onBlur={(e) => {
            // The submit button checks by itself. An error appearing now would move the
            // button away from under the pointer, and the click would be lost.
            if (!e.relatedTarget?.matches("[type=submit]")) check();
          }}
        />
        <button type="button" className="calendar" aria-label="Chọn ngày trên lịch" onClick={openCalendar}>
          <Icon name="calendar" />
        </button>
        <input
          ref={picker}
          className="picker"
          type="date"
          tabIndex={-1}
          aria-hidden="true"
          value={parseVnDate(text).iso ?? ""}
          onChange={(e) => {
            if (!e.target.value) return;
            onText(vnDate(e.target.value));
            onProblem("");
          }}
        />
      </div>
      <p id="as-of-problem" className="field-problem" role="alert">
        {problem}
      </p>
    </div>
  );
}
