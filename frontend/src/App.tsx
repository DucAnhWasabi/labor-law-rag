import { useEffect, useState } from "react";

type ApiStatus = "checking" | "ok" | "down";

const STATUS_LABEL: Record<ApiStatus, string> = {
  checking: "Đang kiểm tra kết nối máy chủ…",
  ok: "Máy chủ đang hoạt động",
  down: "Không kết nối được máy chủ",
};

export default function App() {
  const [status, setStatus] = useState<ApiStatus>("checking");

  useEffect(() => {
    fetch("/api/health")
      .then((r) => setStatus(r.ok ? "ok" : "down"))
      .catch(() => setStatus("down"));
  }, []);

  return (
    <main style={{ maxWidth: 720, margin: "3rem auto", fontFamily: "system-ui, sans-serif" }}>
      <h1>Trợ lý hỏi đáp Bộ luật Lao động</h1>
      <p>
        Câu trả lời sẽ kèm trích dẫn Điều/Khoản. Hệ thống từ chối trả lời khi không đủ căn cứ.
      </p>
      <p>
        <strong>Trạng thái:</strong> {STATUS_LABEL[status]}
      </p>
      <p>
        <em>Chức năng hỏi đáp đang được phát triển.</em>
      </p>
    </main>
  );
}
