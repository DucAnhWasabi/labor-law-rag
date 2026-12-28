import type { Citation } from "../api";
import { vnDate } from "../date";
import type { ArticleTarget } from "./ArticleDialog";

interface Props {
  citations: Citation[];
  onOpenArticle: (t: ArticleTarget) => void;
}

export const clauseId = (chunkId: string) => `khoan-${chunkId}`;

/** The cited clauses word for word, grouped by Điều, always open. */
export function LawText({ citations, onOpenArticle }: Props) {
  return (
    <>
      {groupByArticle(citations).map((clauses) => {
        const { article, article_title, intro } = clauses[0];
        return (
          <section key={article} className="sheet" aria-labelledby={`sheet-${article}`}>
            <h3 id={`sheet-${article}`} className="law-title">
              Điều {article}. {article_title}
            </h3>
            {intro && <p className="law intro">{intro}</p>}
            {clauses.map((c, i) => (
              // Clicking the text is a shortcut for "Xem cả Điều", with this clause marked.
              // It must not get in the way of selecting the text.
              // eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-noninteractive-element-interactions
              <div
                key={c.chunk_id}
                id={clauseId(c.chunk_id)}
                className="clause"
                role="group"
                aria-label={c.citation}
                tabIndex={-1} // the links in the answer move the focus here
                onClick={() => {
                  if (!window.getSelection()?.toString()) {
                    onOpenArticle({ article, chunkIds: [c.chunk_id] });
                  }
                }}
              >
                <LawParagraphs text={c.content} />
                <div className="clause-foot">
                  <Effect clause={c} />
                  {i === 0 && (
                    <button
                      type="button"
                      className="link"
                      onClick={(e) => {
                        e.stopPropagation();
                        onOpenArticle({ article, chunkIds: clauses.map((x) => x.chunk_id) });
                      }}
                    >
                      Xem cả Điều {article}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </section>
        );
      })}
    </>
  );
}

/** Điều in the order they were cited, their clauses in the order of the Code. */
export function groupByArticle(citations: Citation[]): Citation[][] {
  const articles = new Map<number, Citation[]>();
  for (const c of citations) articles.set(c.article, [...(articles.get(c.article) ?? []), c]);
  return [...articles.values()].map((clauses) => clauses.sort(byClause));
}

const byClause = (a: Citation, b: Citation) =>
  (a.clause ?? "").localeCompare(b.clause ?? "", "vi", { numeric: true });

/** Since when this wording applies and, if it was changed, by which law. Per clause:
 * the clauses of one Điều can have different dates. */
export function Effect({
  clause: c,
}: {
  clause: Pick<Citation, "text_effective_from" | "change_type" | "amended_by">;
}) {
  const from = `Áp dụng từ ${vnDate(c.text_effective_from)}`;
  if (!c.change_type) return <p className="effect">{from}</p>;
  return (
    <p className="effect changed">
      <strong>
        {c.change_type === "amended" ? "Đã sửa đổi" : "Được bổ sung"}. {from}
      </strong>
      {c.amended_by.length > 0 && <>, theo {c.amended_by.join("; ")}</>}.
    </p>
  );
}

/** One paragraph per line of the source; "a)", "b)" lines are indented. */
export function LawParagraphs({ text }: { text: string }) {
  return (
    <>
      {text.split("\n").map((line, i) => (
        <p key={i} className={/^\p{L}{1,2}\)/u.test(line) ? "law point" : "law"}>
          {line}
        </p>
      ))}
    </>
  );
}
