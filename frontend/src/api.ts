/** Types and calls of the backend API (backend/app/api). */

export interface Citation {
  chunk_id: string;
  citation: string;
  article: number;
  clause: string | null;
  article_title: string;
  intro: string;
  content: string;
  text_effective_from: string;
  change_type: "added" | "amended" | null;
  amended_by: string[];
  source_page: string;
}

export type RefusalReason =
  | "version_unavailable"
  | "insufficient_evidence"
  | "no_valid_citation"
  | "no_context"
  | "llm_refusal"
  | "not_specified"
  | "output_filtered";

export interface Answer {
  question: string;
  as_of: string;
  answer: string;
  refused: boolean;
  refusal_reason: RefusalReason | null;
  citations: Citation[];
  nearest: Citation[];
  warnings: string[];
  removed_sentences: number;
  retrieval: { chunk_id: string; status: string }[];
  answer_id: string;
  config_version?: string | null;
  from_cache: boolean;
  cached_at: string | null;
}

export interface LawSource {
  title: string;
  document_number: string;
  consolidated_number: string;
  consolidated_date: string;
  effective_from: string;
  coverage_until: string;
  not_included: string[];
  source_page: string;
}

export interface Article {
  article: number;
  heading: string;
  article_title: string;
  chapter: string;
  chapter_title: string;
  intro: string;
  clauses: {
    chunk_id: string;
    citation: string;
    clause: string | null;
    content: string;
    text_effective_from: string;
    change_type: "added" | "amended" | null;
    amended_by: string[];
  }[];
  source: LawSource;
}

export interface Meta {
  source: LawSource;
  max_question_chars: number;
  demo_video_url: string | null;
}

export type FeedbackReason =
  | "wrong"
  | "incomplete"
  | "wrong_citation"
  | "should_answer"
  | "unclear"
  | "other";

export interface Feedback {
  answer_id: string;
  helpful: boolean;
  reason?: FeedbackReason;
  note?: string;
  refused: boolean;
  config_version?: string | null;
  consent: boolean;
  question?: string;
  answer?: string;
}

export interface Api {
  ask(question: string, asOf: string, signal: AbortSignal): Promise<Answer>;
  article(number: number, signal: AbortSignal): Promise<Article>;
  meta(): Promise<Meta>;
  feedback(f: Feedback): Promise<void>;
}

/** Any failure, with a message that can be shown. NETWORK and CLIENT_TIMEOUT are ours. */
export class ApiFailure extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly retryAfter: number | null = null,
  ) {
    super(message);
  }
}

// The server stops at 45 s plus 5 s of queueing and answers with its own error.
const TIMEOUT_MS = 60_000;

const NETWORK_MESSAGE = "Không kết nối được tới máy chủ. Hãy kiểm tra mạng rồi thử lại.";

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
  let status: number;
  let body: unknown;
  try {
    const r = await fetch(`/api${path}`, { ...init, signal });
    status = r.status;
    body = await r.json().catch(() => null);
    if (r.ok && body !== null) return body as T;
  } catch (e) {
    if (init.signal?.aborted) throw e; // the user cancelled
    if (timeout.aborted) {
      throw new ApiFailure("CLIENT_TIMEOUT", "Máy chủ không phản hồi. Vui lòng thử lại.");
    }
    throw new ApiFailure("NETWORK", NETWORK_MESSAGE);
  }
  const error = (body as { error?: { code: string; message: string; retry_after?: number } } | null)
    ?.error;
  if (error) throw new ApiFailure(error.code, error.message, error.retry_after ?? null);
  // Not our API: a proxy in front of a stopped server.
  throw status >= 500
    ? new ApiFailure("NETWORK", NETWORK_MESSAGE)
    : new ApiFailure("INTERNAL", "Hệ thống gặp lỗi. Vui lòng thử lại sau.");
}

const post = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const httpApi: Api = {
  ask: (question, asOf, signal) =>
    call<Answer>("/ask", { ...post({ question, as_of: asOf }), signal }),
  article: (number, signal) => call<Article>(`/articles/${number}`, { signal }),
  meta: () => call<Meta>("/meta"),
  feedback: async (f) => {
    await call("/feedback", post(f));
  },
};
