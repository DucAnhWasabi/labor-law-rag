import example from "../data/example-clause.json";

// Shown only if the text of the law has these very words.
const MARKED = ["vì lý do bất khả kháng", "không được chậm quá 30 ngày"];

/** Khoản 4 Điều 97, whole and word for word: written by scripts/make_ui_samples.py. */
export function ExampleClause() {
  const parts = example.content.split(new RegExp(`(${MARKED.join("|")})`));
  return (
    <figure className="example">
      <blockquote>
        <p className="law-title">{example.heading}</p>
        <p className="law">
          {parts.map((t, i) => (MARKED.includes(t) ? <mark key={i}>{t}</mark> : t))}
        </p>
      </blockquote>
      <figcaption>Điều kiện và ngoại lệ thường nằm ngay trong lời luật.</figcaption>
    </figure>
  );
}
