import { useLayoutEffect, useRef, useState } from "react";
import type { Answer, Api, Citation, RefusalReason } from "../api";
import { linkCitations } from "../cite";
import { vnDate } from "../date";
import { displayText } from "../displayText";
import { vnTime } from "../format";
import { COLUMNS, useMedia } from "../useMedia";
import type { ArticleTarget } from "./ArticleDialog";
import { EMPTY_DRAFT, FeedbackForm } from "./FeedbackForm";
import { Icon } from "./Icon";
import { clauseId, groupByArticle, LawText } from "./LawText";

interface Props {
  answer: Answer;
  api: Api;
  showQuestion: boolean; // false where the page shows it right above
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

/** A clause that answers was amended later, and its older wording is not in the data. */
const hasOldWording = (a: Answer) => a.retrieval.some((h) => h.status === "refused_amended");

function refusalTitle(a: Answer): string {
  if (hasOldWording(a)) return "Chưa có lời văn áp dụng cho ngày bạn chọn";
  return REFUSAL_TITLES[a.refusal_reason ?? "no_valid_citation"];
}

const GAP = 16;

/**
 * Keeps the answer in place while the law scrolls. A column taller than the screen first
 * scrolls to its end and stays there, so that nothing in it is out of reach.
 */
function useStickyTop() {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = ref.current!;
    const measure = () => {
      const top = Math.min(GAP, window.innerHeight - el.offsetHeight - GAP);
      el.style.setProperty("--stick-top", `${top}px`);
    };
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    window.addEventListener("resize", measure);
    measure();
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, []);
  return ref;
}

/** Scrolls to a clause, moves the focus there and lights it up for a moment. */
function showClause(chunkId: string) {
  const el = document.getElementById(clauseId(chunkId));
  if (!el) return;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.focus({ preventScroll: true });
  el.scrollIntoView({ block: "start", behavior: still ? "auto" : "smooth" });
  const color = getComputedStyle(el).getPropertyValue("--highlight");
  const on = { backgroundColor: color, boxShadow: `0 0 0 0.5rem ${color}` };
  const off = { backgroundColor: "transparent", boxShadow: "0 0 0 0.5rem transparent" };
  for (const a of el.getAnimations()) a.cancel();
  // With reduced motion the colour goes away at once instead of fading.
  el.animate([on, { ...on, offset: still ? 0.99 : 0.6 }, off], { duration: 2600 });
}

export function ResultView({ answer: a, api, showQuestion, onOpenArticle }: Props) {
  const main = useStickyTop();
  const columns = useMedia(COLUMNS);
  const law = a.refused ? a.nearest : a.citations;
  const [draft, setDraft] = useState(EMPTY_DRAFT);
  const feedback = <FeedbackForm answer={a} api={api} draft={draft} onDraft={setDraft} />;
  return (
    <article className={law.length ? "outcome with-law" : "outcome"}>
      <div ref={main} className="outcome-main">
        {showQuestion && !a.refused && <h1 className="title">{a.question}</h1>}
        {a.warnings.map((w) => (
          <div key={w} className="note warning">
            <Icon name="calendarAlert" />
            <p>
              <strong>Lưu ý hiệu lực.</strong> {w}
            </p>
          </div>
        ))}
        {a.refused ? <Refusal answer={a} /> : <Reply answer={a} />}
        {!a.refused && a.removed_sentences > 0 && (
          <p className="context">
            Đã bỏ {a.removed_sentences} câu có địa chỉ hoặc số liên hệ không có trong luật.
          </p>
        )}
        {/* The fields above can be edited after the answer: say what this one belongs to. */}
        {(showQuestion || a.from_cache) && (
          <p className="context">
            {showQuestion && a.refused && `Câu hỏi: ${a.question} `}
            {showQuestion && `Luật áp dụng tại ngày ${vnDate(a.as_of)}. `}
            {a.from_cache &&
              a.cached_at &&
              `Câu trả lời đã lưu từ ${vnTime(a.cached_at)} cho cùng câu hỏi.`}
          </p>
        )}
        {columns && feedback}
      </div>

      {law.length > 0 && (
        <section
          className={a.refused ? "outcome-law nearest" : "outcome-law"}
          aria-labelledby="law-title"
        >
          <div className="law-head">
            <h2 id="law-title">
              {a.refused ? "Các khoản gần nhất tìm được" : "Nguyên văn các khoản được trích"}
            </h2>
            <p>
              {a.refused
                ? "Có nội dung gần với câu hỏi, không phải căn cứ trả lời."
                : countText(law)}
            </p>
          </div>
          <LawText citations={law} onOpenArticle={onOpenArticle} />
        </section>
      )}
      {!columns && feedback}
    </article>
  );
}

function countText(law: Citation[]): string {
  const clauses = law.filter((c) => c.clause !== null).length;
  const articles = `${groupByArticle(law).length} Điều`;
  return clauses ? `${clauses} khoản, ${articles}` : articles;
}

/** Text and links to the cited clauses only: React escapes the rest, nothing becomes HTML. */
function Paragraphs({ text, citations }: { text: string; citations: Citation[] }) {
  return (
    <div className="reply">
      {displayText(text)
        .split("\n")
        .filter((line) => line.trim())
        .map((line, i) => (
          <p key={i}>
            {linkCitations(line, citations).map(({ text: t, cited }, j) =>
              cited ? (
                <a
                  key={j}
                  className="cite"
                  href={`#${clauseId(cited.chunk_id)}`}
                  aria-label={/điều/iu.test(t) ? undefined : cited.citation}
                  onClick={(e) => {
                    e.preventDefault();
                    showClause(cited.chunk_id);
                  }}
                >
                  <span>{t}</span>
                </a>
              ) : (
                t
              ),
            )}
          </p>
        ))}
    </div>
  );
}

function Reply({ answer: a }: { answer: Answer }) {
  return (
    <>
      <h2 className="byline" data-outcome tabIndex={-1}>
        Trả lời do AI soạn
      </h2>
      <Paragraphs text={a.answer} citations={a.citations} />
      <div className="note compare">
        <Icon name="warning" />
        <p>
          Câu trả lời có thể thiếu điều kiện hoặc ngoại lệ. Hãy đối chiếu với nguyên văn khoản luật.
        </p>
      </div>
    </>
  );
}

function Refusal({ answer: a }: { answer: Answer }) {
  const judged = a.refusal_reason === "insufficient_evidence" || a.refusal_reason === "not_specified";
  // Not "the Code says nothing" but "not for this date": its own sign, not only its own words.
  const dated = a.refusal_reason === "version_unavailable" || a.refusal_reason === "no_context";
  return (
    <div className="refusal">
      {dated && <Icon name={hasOldWording(a) ? "document" : "calendarAlert"} />}
      <h2 className="title" data-outcome tabIndex={-1}>
        {refusalTitle(a)}
      </h2>
      <Paragraphs text={a.answer} citations={a.citations} />
      {judged && (
        <div className="try">
          <p>Bạn có thể thử</p>
          <ul>
            <li>Tìm trong luật hoặc nghị định khác, vì nội dung này có thể nằm ở đó.</li>
            <li>
              Hỏi lại bằng cách diễn đạt khác, vì hệ thống cũng có thể đã bỏ sót điều khoản.
            </li>
          </ul>
        </div>
      )}
    </div>
  );
}
