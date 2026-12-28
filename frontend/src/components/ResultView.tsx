import { useLayoutEffect, useRef, useState } from "react";
import type { Answer, Api, RefusalReason } from "../api";
import { vnDate, vnTime } from "../format";
import type { ArticleTarget } from "./ArticleDialog";
import { FeedbackForm } from "./FeedbackForm";
import { LawText } from "./LawText";

interface Props {
  answer: Answer;
  api: Api;
  onOpenArticle: (t: ArticleTarget) => void;
}

const REFUSAL_TITLES: Record<RefusalReason, string> = {
  insufficient_evidence: "Không tìm thấy quy định về nội dung này trong Bộ luật Lao động",
  not_specified: "Không tìm thấy quy định về nội dung này trong Bộ luật Lao động",
  no_valid_citation: "Không tìm thấy căn cứ trong Bộ luật Lao động",
  no_context: "Không có quy định áp dụng cho ngày đã chọn",
  version_unavailable: "Không có văn bản áp dụng cho ngày đã chọn",
  output_filtered: "Hệ thống không trả lời câu hỏi này",
  llm_refusal: "Hệ thống không trả lời câu hỏi này",
};

function refusalTitle(a: Answer): string {
  // A clause that answers was amended later, and its older wording is not in the data.
  if (a.retrieval.some((h) => h.status === "refused_amended")) {
    return "Chưa có lời văn áp dụng cho ngày bạn chọn";
  }
  return REFUSAL_TITLES[a.refusal_reason ?? "no_valid_citation"];
}

/** Sticky only while the whole block fits on the screen: the end of a taller one could
 * not be reached before the law text had been scrolled past. */
function useFitsScreen() {
  const ref = useRef<HTMLDivElement>(null);
  const [fits, setFits] = useState(false);
  useLayoutEffect(() => {
    const el = ref.current!;
    const measure = () => setFits(el.offsetHeight + 32 <= window.innerHeight);
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    window.addEventListener("resize", measure);
    measure();
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, []);
  return { ref, fits };
}

export function ResultView({ answer: a, api, onOpenArticle }: Props) {
  const { ref, fits } = useFitsScreen();
  const law = a.refused ? a.nearest : a.citations;
  return (
    <article className={law.length ? "outcome with-law" : "outcome"}>
      <div ref={ref} className={fits ? "outcome-main fits" : "outcome-main"}>
        <p className="asked">{a.question}</p>
        {a.warnings.map((w) => (
          <p key={w} className="warning">
            <strong>Lưu ý hiệu lực.</strong> {w}
          </p>
        ))}
        {a.refused ? <Refusal answer={a} /> : <Reply answer={a} />}
        {!a.refused && a.removed_sentences > 0 && (
          <p className="context">
            Đã bỏ {a.removed_sentences} câu có địa chỉ hoặc số liên hệ không có trong luật.
          </p>
        )}
        <p className="context">
          Luật áp dụng tại ngày {vnDate(a.as_of)}.
          {a.from_cache &&
            a.cached_at &&
            ` Câu trả lời đã lưu từ ${vnTime(a.cached_at)} cho cùng câu hỏi.`}
        </p>
      </div>

      {law.length > 0 && (
        <section className="outcome-law" aria-labelledby="law-title">
          <h2 id="law-title">
            {a.refused ? "Các khoản gần nhất tìm được" : "Nguyên văn các khoản được trích"}
          </h2>
          {a.refused && (
            <p>Các khoản này có nội dung gần với câu hỏi, không phải căn cứ trả lời.</p>
          )}
          <LawText citations={law} onOpenArticle={onOpenArticle} />
        </section>
      )}
      <FeedbackForm answer={a} api={api} />
    </article>
  );
}

/** Text only: React escapes it, so nothing the model writes becomes HTML. */
function Paragraphs({ text }: { text: string }) {
  return (
    <div className="reply">
      {text
        .split("\n")
        .filter((line) => line.trim())
        .map((line, i) => (
          <p key={i}>{line}</p>
        ))}
    </div>
  );
}

function Reply({ answer: a }: { answer: Answer }) {
  return (
    <>
      <h2 data-outcome tabIndex={-1}>
        Trả lời do AI soạn
      </h2>
      <Paragraphs text={a.answer} />
      <p className="compare">
        Câu trả lời có thể thiếu điều kiện hoặc ngoại lệ. Hãy đối chiếu với nguyên văn khoản luật.
      </p>
    </>
  );
}

function Refusal({ answer: a }: { answer: Answer }) {
  const judged = a.refusal_reason === "insufficient_evidence" || a.refusal_reason === "not_specified";
  return (
    <div className="refusal">
      <h2 data-outcome tabIndex={-1}>
        {refusalTitle(a)}
      </h2>
      <Paragraphs text={a.answer} />
      {judged && (
        <p>
          Nội dung này có thể nằm ở luật hoặc nghị định khác. Hệ thống cũng có thể đã bỏ sót điều
          khoản liên quan. Bạn hãy thử hỏi lại bằng cách diễn đạt khác.
        </p>
      )}
    </div>
  );
}
