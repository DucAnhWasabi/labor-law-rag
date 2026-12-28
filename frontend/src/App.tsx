import { useCallback, useEffect, useRef, useState } from "react";
import { type Answer, type Api, ApiFailure, type Meta } from "./api";
import { ArticleDialog, type ArticleTarget } from "./components/ArticleDialog";
import { ArticleLookup } from "./components/ArticleLookup";
import { AskForm } from "./components/AskForm";
import { ErrorPanel } from "./components/ErrorPanel";
import { ExampleClause } from "./components/ExampleClause";
import { Loading } from "./components/Loading";
import { ResultView } from "./components/ResultView";
import { parseVnDate, vnDate } from "./date";
import { todayVn } from "./format";
import { COLUMNS, ROW, useMedia } from "./useMedia";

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
  const [dateText, setDateText] = useState(() => vnDate(start?.asOf ?? todayVn()));
  const [asked, setAsked] = useState({ question: "", asOf: "" }); // what the result is about
  const [editing, setEditing] = useState(false); // phone: the form is open above a result
  const [state, setState] = useState<State>({ kind: "idle" });
  const [meta, setMeta] = useState<Meta | null>(null);
  const [target, setTarget] = useState<ArticleTarget | null>(null);
  const running = useRef<AbortController | null>(null);
  const band = useRef<HTMLElement>(null);
  const result = useRef<HTMLDivElement>(null);
  const focusQuestion = useRef(false);
  const row = useMedia(ROW);
  const columns = useMedia(COLUMNS);

  const ask = useCallback(
    async (q: string, date: string) => {
      running.current?.abort();
      const ctl = new AbortController();
      running.current = ctl;
      setQuestion(q);
      setDateText(vnDate(date));
      setAsked({ question: q, asOf: date });
      setEditing(false);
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
    if (state.kind === "loading" && document.activeElement === document.body) {
      // The control that was used is gone (the form on a phone, a suggested question).
      result.current?.querySelector<HTMLElement>("[data-loading]")?.focus({ preventScroll: true });
    }
    if (state.kind === "done" || state.kind === "failed") {
      result.current?.querySelector<HTMLElement>("[data-outcome]")?.focus({ preventScroll: true });
      const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
      // On a phone the question stands in the band right above the result: show both.
      const to = matchMedia(ROW).matches ? result.current : band.current;
      to?.scrollIntoView({ block: "start", behavior: still ? "auto" : "smooth" });
    }
  }, [state]);

  useEffect(() => {
    if (!focusQuestion.current) return;
    focusQuestion.current = false;
    const field = document.getElementById("question") as HTMLTextAreaElement | null;
    field?.focus();
    field?.setSelectionRange(field.value.length, field.value.length);
  });

  const submit = (q: string, iso: string) => void ask(q, iso);
  const suggest = (q: string) => {
    const { iso } = parseVnDate(dateText);
    if (iso) void ask(q, iso);
    else document.getElementById("as-of")?.focus(); // the field already says what is wrong
  };
  const edit = () => {
    setEditing(true);
    focusQuestion.current = true;
  };
  const cancel = () => {
    running.current?.abort();
    setState({ kind: "idle" });
    focusQuestion.current = true;
  };
  const openArticle = useCallback((t: ArticleTarget) => setTarget(t), []);

  const idle = state.kind === "idle";
  const phoneBand = !row && !idle && !editing;

  const form = (
    <AskForm
      question={question}
      onQuestion={setQuestion}
      dateText={dateText}
      onDateText={setDateText}
      maxChars={meta?.max_question_chars ?? 500}
      busy={state.kind === "loading"}
      compact={!idle && row}
      onSubmit={submit}
    />
  );
  const lookup = <ArticleLookup onOpen={openArticle} />;

  return (
    <>
      {sample && <p className="sample-flag">Dữ liệu mẫu, không phải câu trả lời thật</p>}
      <header className="top">
        <a href="/" className="brand">
          <span aria-hidden="true">§</span>
          Hỏi đáp Bộ luật Lao động
        </a>
        {row && lookup}
      </header>

      <main>
        <section ref={band} className={idle ? "band hero" : "band"} aria-label="Đặt câu hỏi">
          {phoneBand ? (
            <div className="asked">
              <h1>{asked.question}</h1>
              <div>
                <p>Luật tại ngày {vnDate(asked.asOf)}</p>
                {state.kind !== "loading" && (
                  <button type="button" className="primary" onClick={edit}>
                    Hỏi câu khác
                  </button>
                )}
              </div>
            </div>
          ) : (
            <>
              <div className="hero-main">
                {idle && (
                  <div className="intro-text">
                    <h1>Hỏi đáp Bộ luật Lao động</h1>
                    <p>Mỗi câu trả lời đi kèm nguyên văn điều khoản để bạn đối chiếu.</p>
                  </div>
                )}
                {form}
              </div>
              {idle && columns && <ExampleClause />}
            </>
          )}
        </section>

        {idle && (
          <section className="suggestions" aria-labelledby="suggestions-title">
            <h2 id="suggestions-title">Câu hỏi gợi ý</h2>
            <ul>
              {SUGGESTIONS.map((s) => (
                <li key={s}>
                  <button type="button" onClick={() => suggest(s)}>
                    {s}
                    <span aria-hidden="true">→</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* One column: the example comes after the questions, in the document too. */}
        {idle && !columns && (
          <div className="band">
            <ExampleClause />
          </div>
        )}

        <div role="status" className="visually-hidden">
          {state.kind === "loading" && "Đang tìm câu trả lời."}
          {state.kind === "done" &&
            (state.answer.refused ? "Hệ thống không trả lời câu hỏi này." : "Đã có câu trả lời.")}
        </div>

        <div ref={result} className="result">
          {state.kind === "loading" && <Loading onCancel={cancel} />}
          {state.kind === "failed" && (
            <ErrorPanel
              failure={state.failure}
              demoVideoUrl={meta?.demo_video_url ?? null}
              onReadLaw={() => document.getElementById("lookup")?.focus()}
              onRetry={() => void ask(asked.question, asked.asOf)}
            />
          )}
          {state.kind === "done" && (
            <ResultView
              key={state.answer.answer_id}
              answer={state.answer}
              api={api}
              showQuestion={!phoneBand}
              onOpenArticle={openArticle}
            />
          )}
        </div>

        {!row && lookup}
      </main>

      <footer className="foot">
        <p>
          Công cụ tra cứu, không thay thế tư vấn pháp lý. Không nhập thông tin cá nhân. Câu hỏi được
          gửi tới dịch vụ AI bên thứ ba.
        </p>
        {meta && (
          <p>
            Nguồn: Văn bản hợp nhất {meta.source.consolidated_number} ngày{" "}
            {vnDate(meta.source.consolidated_date)},{" "}
            <strong>chưa gồm {meta.source.not_included.join(", ")}</strong>, áp dụng đến hết{" "}
            {vnDate(meta.source.coverage_until)}.{" "}
            <a href={meta.source.source_page} target="_blank" rel="noreferrer">
              Xem trên Công báo Chính phủ
              <span className="visually-hidden"> (mở trang mới)</span>
            </a>
          </p>
        )}
      </footer>

      {target && <ArticleDialog api={api} target={target} onClose={() => setTarget(null)} />}
    </>
  );
}
