import { useEffect, useRef, useState } from "react";
import { type Api, ApiFailure, type Article } from "../api";
import { vnDate } from "../format";
import { LawParagraphs } from "./LawText";

export interface ArticleTarget {
  article: number;
  chunkId?: string; // clause to mark and scroll to
}

interface Props {
  api: Api;
  target: ArticleTarget;
  onClose: () => void;
}

/** A whole Điều. A native modal dialog: focus stays inside, Esc closes, focus returns. */
export function ArticleDialog({ api, target, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [article, setArticle] = useState<Article | null>(null);
  const [failure, setFailure] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const d = dialog.current!;
    const opener = document.activeElement as HTMLElement | null;
    if (!d.open) d.showModal();
    return () => {
      d.close();
      opener?.focus();
    };
  }, []);

  useEffect(() => {
    const ctl = new AbortController();
    setFailure("");
    setArticle(null);
    api.article(target.article, ctl.signal).then(setArticle, (e) => {
      if (!ctl.signal.aborted) {
        setFailure(e instanceof ApiFailure ? e.message : "Hệ thống gặp lỗi. Vui lòng thử lại.");
      }
    });
    return () => ctl.abort();
  }, [api, target, attempt]);

  useEffect(() => {
    if (article) dialog.current?.querySelector(".marked")?.scrollIntoView({ block: "center" });
  }, [article]);

  return (
    <dialog
      ref={dialog}
      className="article-dialog"
      aria-labelledby="article-title"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === dialog.current) onClose(); // the backdrop
      }}
    >
      <div className="article-box">
        <header>
          <h2 id="article-title">{article?.heading ?? `Điều ${target.article}`}</h2>
          <button type="button" className="secondary" onClick={onClose}>
            Đóng
          </button>
        </header>
        <div className="article-body" tabIndex={0} role="region" aria-labelledby="article-title">
          {!article && !failure && <p role="status">Đang tải nguyên văn…</p>}
          {failure && (
            <div role="alert">
              <p>{failure}</p>
              <button type="button" className="secondary" onClick={() => setAttempt(attempt + 1)}>
                Thử lại
              </button>
            </div>
          )}
          {article && <ArticleText article={article} marked={target.chunkId} />}
        </div>
      </div>
    </dialog>
  );
}

function ArticleText({ article: a, marked }: { article: Article; marked?: string }) {
  const dates = new Set(a.clauses.map((c) => c.text_effective_from));
  const oneDate = dates.size === 1;
  return (
    <>
      <p className="chapter">
        Chương {a.chapter}. {a.chapter_title}
      </p>
      {a.intro && <p className="law intro">{a.intro}</p>}
      {a.clauses.map((c) => (
        <div key={c.chunk_id} className={c.chunk_id === marked ? "clause marked" : "clause"}>
          {c.chunk_id === marked && <p className="mark-label">Khoản bạn chọn</p>}
          <LawParagraphs text={c.content} />
          {(!oneDate || c.change_type) && (
            <p className="effect">
              Hiệu lực từ {vnDate(c.text_effective_from)}
              {c.change_type === "amended" && ", đã được sửa đổi"}
              {c.change_type === "added" && ", được bổ sung"}
              {c.amended_by.length > 0 && ` bởi ${c.amended_by.join(", ")}`}
            </p>
          )}
        </div>
      ))}
      <div className="article-source">
        {oneDate && <p>Hiệu lực từ {vnDate([...dates][0])}.</p>}
        <p>
          Nguồn: Văn bản hợp nhất {a.source.consolidated_number} ngày{" "}
          {vnDate(a.source.consolidated_date)}, chưa gồm {a.source.not_included.join(", ")}.{" "}
          <a href={a.source.source_page} target="_blank" rel="noreferrer">
            Xem trên Công báo Chính phủ
            <span className="visually-hidden"> (mở trang mới)</span>
          </a>
        </p>
      </div>
    </>
  );
}
