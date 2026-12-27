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
  insufficient_evidence: "Bộ luật Lao động không quy định nội dung này",
  not_specified: "Bộ luật Lao động không quy định nội dung này",
  no_valid_citation: "Không tìm thấy căn cứ trong Bộ luật Lao động",
  no_context: "Không có quy định áp dụng cho ngày đã chọn",
  version_unavailable: "Không có văn bản áp dụng cho ngày đã chọn",
  llm_refusal: "Hệ thống không trả lời câu hỏi này",
};

export function ResultView({ answer: a, api, onOpenArticle }: Props) {
  const law = a.refused ? a.nearest : a.citations;
  return (
    <article className={law.length ? "outcome with-law" : "outcome"}>
      <div className="outcome-main">
        <p className="asked">{a.question}</p>
        {a.warnings.map((w) => (
          <p key={w} className="warning">
            <strong>Lưu ý hiệu lực.</strong> {w}
          </p>
        ))}
        {a.refused ? <Refusal answer={a} /> : <Reply answer={a} />}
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
          {a.refused ? (
            <p>Các khoản này có nội dung gần với câu hỏi, không phải căn cứ trả lời.</p>
          ) : (
            <p className="compare">
              Câu trả lời có thể thiếu điều kiện hoặc ngoại lệ. Hãy đối chiếu với nguyên văn bên
              dưới.
            </p>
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
        Trả lời
      </h2>
      <Paragraphs text={a.answer} />
    </>
  );
}

function Refusal({ answer: a }: { answer: Answer }) {
  const judged = a.refusal_reason === "insufficient_evidence" || a.refusal_reason === "not_specified";
  return (
    <div className="refusal">
      <h2 data-outcome tabIndex={-1}>
        {REFUSAL_TITLES[a.refusal_reason ?? "no_valid_citation"]}
      </h2>
      <Paragraphs text={a.answer} />
      {judged && (
        <p>
          Nội dung này có thể nằm ở luật hoặc nghị định khác. Hệ thống cũng có thể đã bỏ sót điều
          khoản liên quan, bạn hãy thử hỏi lại bằng cách diễn đạt khác.
        </p>
      )}
    </div>
  );
}
