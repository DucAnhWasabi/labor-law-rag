import { type FormEvent, type KeyboardEvent, useState } from "react";
import { parseVnDate } from "../date";
import { DateField } from "./DateField";

interface Props {
  question: string;
  onQuestion: (q: string) => void;
  dateText: string;
  onDateText: (d: string) => void;
  maxChars: number;
  busy: boolean;
  compact: boolean; // one row, once a question has been asked
  onSubmit: (q: string, iso: string) => void;
}

export function AskForm(p: Props) {
  const [problem, setProblem] = useState("");
  const [dateProblem, setDateProblem] = useState("");
  const length = p.question.trim().length;
  const tooLong = length > p.maxChars;

  const submit = (e?: FormEvent) => {
    e?.preventDefault();
    if (p.busy) return;
    const q = p.question.trim();
    const date = parseVnDate(p.dateText);
    const wrong = !/[\p{L}\p{N}]/u.test(q)
      ? "Vui lòng nhập câu hỏi."
      : tooLong
        ? `Vui lòng rút gọn còn tối đa ${p.maxChars} ký tự.`
        : "";
    setProblem(wrong);
    setDateProblem(date.problem ?? "");
    if (wrong) return document.getElementById("question")?.focus();
    if (!date.iso) return document.getElementById("as-of")?.focus();
    p.onSubmit(q, date.iso);
  };

  const onKeyDown = (e: KeyboardEvent) => {
    // Enter sends, unless a Vietnamese input method is still composing the word.
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  };

  return (
    <form className={p.compact ? "ask compact" : "ask"} onSubmit={submit} noValidate>
      <div className="field question">
        <label htmlFor="question">Câu hỏi của bạn</label>
        {/* The same element in both sizes, so that the focus stays where it is. */}
        <textarea
          id="question"
          rows={p.compact ? 1 : 3}
          value={p.question}
          placeholder="Ví dụ: Công ty trả lương chậm thì phải trả thêm gì?"
          aria-describedby={p.compact ? "question-problem" : "question-note question-problem"}
          aria-invalid={problem !== "" || tooLong}
          onChange={(e) => {
            p.onQuestion(e.target.value);
            setProblem("");
          }}
          onKeyDown={onKeyDown}
        />
        {!p.compact && (
          <p id="question-note" className="hint">
            Không nhập thông tin cá nhân. Câu hỏi được gửi tới dịch vụ AI bên thứ ba.
          </p>
        )}
        <p id="question-problem" className="field-problem" role="alert">
          {problem}
        </p>
        {length > p.maxChars * 0.8 && (
          <p className={tooLong ? "count over" : "count"}>
            {length}/{p.maxChars} ký tự
          </p>
        )}
      </div>
      <DateField
        text={p.dateText}
        onText={p.onDateText}
        problem={dateProblem}
        onProblem={setDateProblem}
      />
      <button type="submit" className="primary" aria-disabled={p.busy}>
        {p.busy ? "Đang tìm…" : "Hỏi"}
      </button>
    </form>
  );
}
