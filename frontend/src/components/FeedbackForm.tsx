import { type FormEvent, useState } from "react";
import { type Answer, type Api, ApiFailure, type FeedbackReason } from "../api";

const REASONS: [FeedbackReason, string][] = [
  ["wrong", "Sai nội dung"],
  ["incomplete", "Thiếu điều kiện hoặc ngoại lệ"],
  ["wrong_citation", "Trích dẫn không đúng"],
  ["should_answer", "Bộ luật có quy định nhưng hệ thống không trả lời"],
  ["unclear", "Khó hiểu"],
  ["other", "Lý do khác"],
];

/** Kept by the parent: the form changes place with the width of the window. */
export interface FeedbackDraft {
  helpful: boolean | null;
  reason: FeedbackReason | "";
  note: string;
  consent: boolean;
  status: "open" | "sending" | "sent";
}

export const EMPTY_DRAFT: FeedbackDraft = {
  helpful: null,
  reason: "",
  note: "",
  consent: false,
  status: "open",
};

interface Props {
  answer: Answer;
  api: Api;
  draft: FeedbackDraft;
  onDraft: (update: (d: FeedbackDraft) => FeedbackDraft) => void;
}

export function FeedbackForm({ answer, api, draft, onDraft }: Props) {
  const { helpful, reason, note, consent, status } = draft;
  const set = (change: Partial<FeedbackDraft>) => onDraft((d) => ({ ...d, ...change }));
  const [problem, setProblem] = useState("");

  if (status === "sent") {
    return (
      <p className="feedback" role="status">
        Đã gửi góp ý. Cảm ơn bạn.
      </p>
    );
  }

  const send = async (e: FormEvent) => {
    e.preventDefault();
    if (helpful === null || status === "sending") return;
    if (!helpful && !reason) return setProblem("Vui lòng chọn một lý do.");
    setProblem("");
    set({ status: "sending" });
    try {
      await api.feedback({
        answer_id: answer.answer_id,
        helpful,
        reason: helpful || !reason ? undefined : reason,
        note: note.trim() || undefined,
        refused: answer.refused,
        config_version: answer.config_version,
        consent,
        ...(consent ? { question: answer.question, answer: answer.answer } : {}),
      });
      set({ status: "sent" });
    } catch (err) {
      set({ status: "open" });
      setProblem(err instanceof ApiFailure ? err.message : "Chưa gửi được. Vui lòng thử lại.");
    }
  };

  // The two reasons that make no sense for the outcome at hand are left out.
  const reasons = REASONS.filter(([r]) =>
    answer.refused ? r !== "incomplete" && r !== "wrong_citation" : r !== "should_answer",
  );

  return (
    <form className="feedback" onSubmit={send}>
      <fieldset className="useful">
        <legend>Kết quả này có hữu ích không?</legend>
        {[true, false].map((v) => (
          <label key={String(v)} className="toggle">
            <input
              type="radio"
              name="helpful"
              checked={helpful === v}
              onChange={() => {
                set({ helpful: v });
                setProblem("");
              }}
            />
            {v ? "Hữu ích" : "Không hữu ích"}
          </label>
        ))}
      </fieldset>
      {helpful !== null && (
        <>
          {!helpful && (
            <fieldset className="reasons">
              <legend>Lý do</legend>
              {reasons.map(([value, text]) => (
                <label key={value} className="choice">
                  <input
                    type="radio"
                    name="reason"
                    checked={reason === value}
                    onChange={() => {
                      set({ reason: value });
                      setProblem("");
                    }}
                  />
                  {text}
                </label>
              ))}
            </fieldset>
          )}
          <label htmlFor="note" className="note-label">
            Ghi chú (không bắt buộc)
          </label>
          <textarea
            id="note"
            rows={2}
            maxLength={1000}
            value={note}
            onChange={(e) => set({ note: e.target.value })}
          />
          <label className="choice">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => set({ consent: e.target.checked })}
            />
            Tôi đồng ý lưu câu hỏi và câu trả lời này để cải thiện hệ thống
          </label>
          <p className="hint">
            Nếu không đồng ý, hệ thống chỉ lưu đánh giá, lý do và ghi chú của bạn.
          </p>
          <button type="submit" className="secondary">
            {status === "sending" ? "Đang gửi…" : "Gửi góp ý"}
          </button>
        </>
      )}
      <p className="field-problem" role="alert">
        {problem}
      </p>
    </form>
  );
}
