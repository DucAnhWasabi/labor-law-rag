import type { Citation } from "../api";
import { vnDate } from "../format";
import type { ArticleTarget } from "./ArticleDialog";

interface Props {
  citations: Citation[];
  onOpenArticle: (t: ArticleTarget) => void;
}

/** The cited clauses word for word, grouped by Điều, always open. */
export function LawText({ citations, onOpenArticle }: Props) {
  const articles = new Map<number, Citation[]>();
  for (const c of citations) articles.set(c.article, [...(articles.get(c.article) ?? []), c]);

  return (
    <>
      {[...articles.values()].map((clauses) => {
        const { article, article_title, intro } = clauses[0];
        return (
          <section key={article} className="sheet" aria-labelledby={`sheet-${article}`}>
            <h3 id={`sheet-${article}`}>
              Điều {article}. {article_title}
            </h3>
            {intro && <p className="law intro">{intro}</p>}
            {[...clauses].sort(byClause).map((c) => {
              const open = () => onOpenArticle({ article, chunkId: c.chunk_id });
              return (
                // The button is the accessible way in; clicking the text is a shortcut
                // that must not get in the way of selecting it.
                // eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions
                <div
                  key={c.chunk_id}
                  className="clause"
                  onClick={() => {
                    if (!window.getSelection()?.toString()) open();
                  }}
                >
                  <LawParagraphs text={c.content} />
                  <Effect clause={c} />
                  <button
                    type="button"
                    className="link"
                    onClick={(e) => {
                      e.stopPropagation();
                      open();
                    }}
                  >
                    {c.citation}: xem cả Điều
                  </button>
                </div>
              );
            })}
          </section>
        );
      })}
    </>
  );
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
