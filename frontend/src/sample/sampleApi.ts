/**
 * Sample data for looking at every screen without a server: `npm run dev`, then
 * http://localhost:5173/?mau=tra-loi. Loaded by the dev server only, never built.
 * samples.json comes from scripts/make_ui_samples.py.
 */
import { type Answer, type Api, ApiFailure, type Article, type Meta } from "../api";
import data from "./samples.json";

const answers = data.answers as unknown as Record<string, Answer>;
const articles = data.articles as unknown as Record<string, Article>;

const failure = {
  "mat-mang": new ApiFailure(
    "NETWORK",
    "Không kết nối được tới máy chủ. Hãy kiểm tra mạng rồi thử lại.",
  ),
  "het-han-muc": new ApiFailure(
    "DAILY_BUDGET_EXHAUSTED",
    "Hệ thống đã dùng hết lượt trả lời trong 24 giờ qua. Vui lòng quay lại sau. " +
      "Bạn vẫn có thể tra cứu nguyên văn từng Điều.",
    3 * 3600,
  ),
};

const byState: Record<string, Answer> = {
  "tra-loi": answers.answer,
  "canh-bao": answers.warning,
  "tu-choi": answers.refusal,
  "khong-co-van-ban": answers.version,
  "da-sua-doi": answers.amended,
  "thieu-loi-van-cu": answers["old-wording"],
  "tu-bo-nho-dem": { ...answers.answer, from_cache: true, cached_at: "2026-12-28T02:15:00Z" },
};

/** Question and date to show and submit at once; null for the first screen. */
export function sampleStart(state: string): { question: string; asOf: string } | null {
  if (state === "trang-dau") return null;
  const a = byState[state] ?? answers.answer;
  return { question: a.question, asOf: a.as_of };
}

export function sampleApi(state: string): Api {
  return {
    ask: () => {
      if (state === "dang-tai") return new Promise(() => {});
      if (state in failure) return Promise.reject(failure[state as keyof typeof failure]);
      return Promise.resolve(byState[state] ?? answers.answer);
    },
    article: (n) =>
      articles[n]
        ? Promise.resolve(articles[n])
        : Promise.reject(
            new ApiFailure("ARTICLE_NOT_FOUND", "Dữ liệu mẫu chỉ có Điều 99, 102, 129, 139 và 168."),
          ),
    meta: () =>
      Promise.resolve({
        ...(data.meta as Meta),
        demo_video_url: state === "het-han-muc" ? "https://example.com/demo" : null,
      }),
    feedback: () => Promise.resolve(),
  };
}
