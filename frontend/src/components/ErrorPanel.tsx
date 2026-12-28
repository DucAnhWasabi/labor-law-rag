import type { ApiFailure } from "../api";
import { waitText } from "../format";
import { Icon } from "./Icon";

const TITLES: Record<string, string> = {
  NETWORK: "Mất kết nối",
  CLIENT_TIMEOUT: "Chờ quá lâu",
  TIMEOUT: "Chờ quá lâu",
  RATE_LIMITED: "Bạn hỏi hơi nhanh",
  DAILY_BUDGET_EXHAUSTED: "Đã hết lượt trả lời",
  LLM_QUOTA_EXHAUSTED: "Đã hết lượt trả lời",
  LLM_BUSY: "Hệ thống đang bận",
  SERVER_BUSY: "Hệ thống đang bận",
  STARTING: "Hệ thống đang khởi động",
  QUESTION_EMPTY: "Chưa có câu hỏi",
  QUESTION_TOO_LONG: "Câu hỏi quá dài",
};

// Trying again right away cannot help.
const NO_RETRY = new Set([
  "DAILY_BUDGET_EXHAUSTED",
  "LLM_QUOTA_EXHAUSTED",
  "QUESTION_EMPTY",
  "QUESTION_TOO_LONG",
]);
const LIMITS = new Set(["RATE_LIMITED", "DAILY_BUDGET_EXHAUSTED", "LLM_QUOTA_EXHAUSTED"]);

// No more answers today: offer what still works.
const USED_UP = new Set(["DAILY_BUDGET_EXHAUSTED", "LLM_QUOTA_EXHAUSTED"]);

interface Props {
  failure: ApiFailure;
  demoVideoUrl: string | null;
  onRetry: () => void;
  onReadLaw: () => void;
}

export function ErrorPanel({ failure, demoVideoUrl, onRetry, onReadLaw }: Props) {
  const limit = LIMITS.has(failure.code);
  return (
    <section className={limit ? "problem limit" : "problem"} role="alert">
      <Icon name={limit ? "clock" : failure.code === "NETWORK" ? "offline" : "error"} />
      <div>
        <h2 className="title" data-outcome tabIndex={-1}>
          {TITLES[failure.code] ?? "Chưa trả lời được"}
        </h2>
        <p>{failure.message}</p>
        {failure.retryAfter !== null && (
          <p>Thử lại sau khoảng {waitText(failure.retryAfter)}.</p>
        )}
        {USED_UP.has(failure.code) && (
          <>
            {demoVideoUrl && (
              <p>
                Muốn xem hệ thống trả lời thế nào?{" "}
                <a href={demoVideoUrl} target="_blank" rel="noreferrer">
                  Xem video demo
                  <span className="visually-hidden"> (mở trang mới)</span>
                </a>
              </p>
            )}
            <button type="button" className="secondary" onClick={onReadLaw}>
              Đọc nguyên văn một Điều
            </button>
          </>
        )}
        {!NO_RETRY.has(failure.code) && (
          <button type="button" className="secondary" onClick={onRetry}>
            Thử lại
          </button>
        )}
      </div>
    </section>
  );
}
