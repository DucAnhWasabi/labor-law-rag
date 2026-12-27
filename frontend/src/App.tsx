import { useCallback, useEffect, useRef, useState } from "react";
import { type Answer, type Api, ApiFailure, type Meta } from "./api";
import { ArticleDialog, type ArticleTarget } from "./components/ArticleDialog";
import { AskForm } from "./components/AskForm";
import { ErrorPanel } from "./components/ErrorPanel";
import { Loading } from "./components/Loading";
import { ResultView } from "./components/ResultView";
import { todayVn, vnDate } from "./format";

export interface AppProps {
  api: Api;
  start?: { question: string; asOf: string } | null;
  sample?: boolean;
}

type State =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "done"; answer: Answer }
  | { kind: "failed"; failure: ApiFailure };

// Not taken from the evaluation set.
const SUGGESTIONS = [
  "Công ty có được trừ lương khi nhân viên làm hỏng thiết bị không?",
  "Công ty trả lương chậm thì phải trả thêm gì cho người lao động?",
  "Nghỉ Tết Âm lịch được mấy ngày?",
  "Hợp đồng lao động bằng lời nói có giá trị không?",
];

export default function App({ api, start, sample }: AppProps) {
  const [question, setQuestion] = useState(start?.question ?? "");
  const [asOf, setAsOf] = useState(start?.asOf ?? todayVn);
  const [state, setState] = useState<State>({ kind: "idle" });
  const [meta, setMeta] = useState<Meta | null>(null);
  const [target, setTarget] = useState<ArticleTarget | null>(null);
  const running = useRef<AbortController | null>(null);
  const result = useRef<HTMLDivElement>(null);

  const ask = useCallback(
    async (q: string, date: string) => {
      running.current?.abort();
      const ctl = new AbortController();
      running.current = ctl;
      setState({ kind: "loading" });
      try {
        const answer = await api.ask(q, date, ctl.signal);
        if (!ctl.signal.aborted) setState({ kind: "done", answer });
      } catch (e) {
        if (ctl.signal.aborted) return;
        setState({
          kind: "failed",
          failure:
            e instanceof ApiFailure
              ? e
              : new ApiFailure("INTERNAL", "Hệ thống gặp lỗi. Vui lòng thử lại sau."),
        });
      }
    },
    [api],
  );

  useEffect(() => {
    // The page works without it; only the data note is missing.
    api.meta().then(setMeta, () => {});
  }, [api]);

  useEffect(() => {
    if (start) void ask(start.question, start.asOf);
    return () => running.current?.abort();
  }, [start, ask]);

  // Keyboard and screen reader users land on the outcome, not on the old button.
  useEffect(() => {
    if (state.kind === "done" || state.kind === "failed") {
      result.current?.querySelector<HTMLElement>("[data-outcome]")?.focus({ preventScroll: true });
      const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
      result.current?.scrollIntoView({ block: "start", behavior: still ? "auto" : "smooth" });
    }
  }, [state]);

  const submit = (q: string) => {
    setQuestion(q);
    void ask(q, asOf);
  };
  const cancel = () => {
    running.current?.abort();
    setState({ kind: "idle" });
  };
  const openArticle = useCallback((t: ArticleTarget) => setTarget(t), []);

  return (
    <>
      {sample && <p className="sample-flag">Dữ liệu mẫu, không phải câu trả lời thật</p>}
      <header className="page top">
        <h1>Hỏi đáp Bộ luật Lao động</h1>
        <p>Mỗi câu trả lời đi kèm nguyên văn điều khoản để bạn đối chiếu.</p>
      </header>

      <main className={state.kind === "done" ? "page has-answer" : "page"}>
        <div className="ask-area">
          <AskForm
            question={question}
            onQuestion={setQuestion}
            asOf={asOf}
            onAsOf={setAsOf}
            maxChars={meta?.max_question_chars ?? 500}
            busy={state.kind === "loading"}
            onSubmit={submit}
          />
          <aside className="notes" aria-label="Lưu ý">
            <p>
              Công cụ tra cứu, không thay thế tư vấn pháp lý. Không nhập thông tin cá nhân. Câu hỏi
              được gửi tới dịch vụ AI bên thứ ba.
            </p>
            {meta && (
              <p>
                <strong>
                  Dữ liệu chưa gồm {meta.source.not_included.join(", ")}.
                </strong>{" "}
                Nội dung áp dụng đến hết ngày {vnDate(meta.source.coverage_until)}, theo Văn bản
                hợp nhất {meta.source.consolidated_number}.
              </p>
            )}
          </aside>
        </div>

        {state.kind === "idle" && (
          <section className="suggestions" aria-labelledby="suggestions-title">
            <h2 id="suggestions-title">Câu hỏi gợi ý</h2>
            <ul>
              {SUGGESTIONS.map((s) => (
                <li key={s}>
                  <button type="button" onClick={() => submit(s)}>
                    {s}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        <div role="status" className="visually-hidden">
          {state.kind === "loading" && "Đang tìm câu trả lời."}
          {state.kind === "done" &&
            (state.answer.refused ? "Hệ thống không trả lời câu hỏi này." : "Đã có câu trả lời.")}
        </div>

        <div ref={result} className="result">
          {state.kind === "loading" && <Loading onCancel={cancel} />}
          {state.kind === "failed" && (
            <ErrorPanel failure={state.failure} onRetry={() => void ask(question.trim(), asOf)} />
          )}
          {state.kind === "done" && (
            <ResultView
              key={state.answer.answer_id}
              answer={state.answer}
              api={api}
              onOpenArticle={openArticle}
            />
          )}
        </div>

        <ArticleLookup onOpen={openArticle} />
      </main>

      {meta && (
        <footer className="page foot">
          <p>
            Nguồn: {meta.source.title}, số {meta.source.consolidated_number} ngày{" "}
            {vnDate(meta.source.consolidated_date)}.{" "}
            <a href={meta.source.source_page} target="_blank" rel="noreferrer">
              Xem trên Công báo Chính phủ
              <span className="visually-hidden"> (mở trang mới)</span>
            </a>
          </p>
        </footer>
      )}

      {target && <ArticleDialog api={api} target={target} onClose={() => setTarget(null)} />}
    </>
  );
}

function ArticleLookup({ onOpen }: { onOpen: (t: ArticleTarget) => void }) {
  const [number, setNumber] = useState("");
  return (
    <form
      className="lookup"
      onSubmit={(e) => {
        e.preventDefault();
        if (number) onOpen({ article: Number(number) });
      }}
    >
      <label htmlFor="lookup">Đọc nguyên văn một Điều</label>
      <div>
        <input
          id="lookup"
          inputMode="numeric"
          maxLength={3}
          placeholder="Số Điều"
          autoComplete="off"
          value={number}
          onChange={(e) => setNumber(e.target.value.replace(/\D/g, ""))}
        />
        <button type="submit" className="secondary" disabled={!number}>
          Mở Điều
        </button>
      </div>
    </form>
  );
}
