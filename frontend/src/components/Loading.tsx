import { useEffect, useState } from "react";

export function Loading({ onCancel }: { onCancel: () => void }) {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlow(true), 10_000);
    return () => clearTimeout(t);
  }, []);
  return (
    <section className="loading">
      <h2 className="title" data-loading tabIndex={-1}>
        Đang tìm điều khoản và soạn câu trả lời
      </h2>
      <div className="bar" aria-hidden="true" />
      <p>{slow ? "Lâu hơn dự kiến, có thể mất đến 45 giây." : "Vui lòng chờ trong giây lát."}</p>
      <button type="button" className="secondary" onClick={onCancel}>
        Dừng
      </button>
    </section>
  );
}
