import { type FormEvent, type KeyboardEvent, useState } from "react";
import { vnLongDate } from "../format";

interface Props {
  question: string;
  onQuestion: (q: string) => void;
  asOf: string;
  onAsOf: (d: string) => void;
  maxChars: number;
  busy: boolean;
  onSubmit: (q: string) => void;
}

export function AskForm(p: Props) {
  const [problem, setProblem] = useState("");
  const length = p.question.trim().length;
  const tooLong = length > p.maxChars;

  const submit = (e?: FormEvent) => {
    e?.preventDefault();
    if (p.busy) return;
    const q = p.question.trim();
    if (!/[\p{L}\p{N}]/u.test(q)) return setProblem("Vui lòng nhập câu hỏi.");
    if (tooLong) return setProblem(`Vui lòng rút gọn còn tối đa ${p.maxChars} ký tự.`);
    if (!p.asOf) return setProblem("Vui lòng chọn ngày áp dụng.");
    setProblem("");
    p.onSubmit(q);
  };

  const onKeyDown = (e: KeyboardEvent) => {
    // Enter sends, unless a Vietnamese input method is still composing the word.
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  };

  return (
    <form className="ask" onSubmit={submit} noValidate>
      <label htmlFor="question">Câu hỏi của bạn</label>
      <textarea
        id="question"
        rows={3}
        value={p.question}
        placeholder="Ví dụ: Công ty trả lương chậm thì phải trả thêm gì?"
        aria-describedby="question-problem"
        aria-invalid={problem !== "" || tooLong}
        onChange={(e) => {
          p.onQuestion(e.target.value);
          setProblem("");
        }}
        onKeyDown={onKeyDown}
      />
      <p id="question-problem" className="field-problem" role="alert">
        {problem}
      </p>
      {length > p.maxChars * 0.8 && (
        <p className={tooLong ? "count over" : "count"}>
          {length}/{p.maxChars} ký tự
        </p>
      )}
      <div className="ask-row">
        <div className="date">
          <label htmlFor="as-of">Luật áp dụng tại ngày</label>
          <input
            id="as-of"
            type="date"
            value={p.asOf}
            aria-describedby="as-of-long"
            onChange={(e) => {
              p.onAsOf(e.target.value);
              setProblem("");
            }}
          />
          {/* The browser may show the field month first; this line never does. */}
          <p id="as-of-long" className="hint">
            {p.asOf && `Ngày ${vnLongDate(p.asOf)}`}
          </p>
        </div>
        <button type="submit" className="primary" aria-disabled={p.busy}>
          {p.busy ? "Đang tìm…" : "Hỏi"}
        </button>
      </div>
    </form>
  );
}
