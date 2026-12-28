import { useState } from "react";
import type { ArticleTarget } from "./ArticleDialog";

export function ArticleLookup({ onOpen }: { onOpen: (t: ArticleTarget) => void }) {
  const [number, setNumber] = useState("");
  return (
    <form
      className="lookup"
      onSubmit={(e) => {
        e.preventDefault();
        if (number) onOpen({ article: Number(number), chunkIds: [] });
      }}
    >
      <label htmlFor="lookup">Đọc nguyên văn Điều</label>
      <input
        id="lookup"
        type="text"
        inputMode="numeric"
        maxLength={3}
        placeholder="1–220"
        autoComplete="off"
        value={number}
        onChange={(e) => setNumber(e.target.value.replace(/\D/g, ""))}
      />
      <button type="submit" className="secondary">
        Mở
      </button>
    </form>
  );
}
