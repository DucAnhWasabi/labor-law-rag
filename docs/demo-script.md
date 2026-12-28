# Demo script (2 minutes at most)

Recorded on the production stack at <http://localhost:8088>. The model words its answers
differently each time, so the narration only names what is always on the screen: the layout, the
law text, the date rule and the dashboard. Never read the answer aloud.

## Before recording

1. `docker compose -f compose.prod.yml up -d --wait`, then `python infra/tests/check_stack.py`.
   Wait a minute: the check uses up the read limit.
2. Browser window 1280 × 800, zoom 100 %, no bookmarks bar, notifications off.
3. Tab 1: <http://localhost:8088>. Tab 2: <http://localhost:8088/grafana/>, already signed in,
   range "Last 3 hours". Never record the sign-in.
4. Ask one other question first, so that nothing on screen depends on a first call.
5. Limits: 5 questions a minute and 40 a day per address. Three or four takes in a row are fine.

## Script

| Time | On screen | Narration |
|---|---|---|
| 0:00–0:15 | Tab 1, start page | "This is a question-answering assistant for the Vietnamese Labor Code. A plain language model can invent a legal rule and sound certain. This one has to show the clause it relies on." |
| 0:15–0:40 | Type `Công ty có được trừ lương khi nhân viên làm hỏng thiết bị không?` and press **Hỏi**. Wait for the result. | "I ask in everyday Vietnamese whether a company may deduct pay for broken equipment. The system finds the closest clauses in the Code, and the model may only use those." |
| 0:40–1:00 | Point at the left column, then click a highlighted clause in the answer; the law text on the right is marked. | "On the left is the answer, written by the model. On the right are the cited clauses, word for word. A citation that was not retrieved is rejected. The yellow note says that an answer can miss a condition, so the original is always next to it." |
| 1:00–1:12 | Click **Xem cả Điều**, scroll a little, close. | "One click opens the whole Article, straight from the database, with no model involved." |
| 1:12–1:30 | Set **Luật áp dụng tại ngày** to `01/06/2020`, press **Hỏi**. | "The date matters too. This Code took effect in 2021, so for a day in 2020 the system refuses. That is a rule in code, not a decision of the model." |
| 1:30–1:48 | Tab 2, dashboard, scroll slowly | "In production, everything runs with Docker Compose behind nginx. Grafana shows errors, the time of each step and the token budget. No question text is stored in the metrics." |
| 1:48–2:00 | README, results table | "I ran the test set once, after freezing everything. The results, their confidence intervals and the limitations are in the README." |

## If something goes differently

| What happens | What to do |
|---|---|
| The answer cites other clauses than last time | Go on: the narration names none. |
| The answer is a refusal | Stop and record again. The step at 0:40 needs an answer. |
| No clause is highlighted in the answer text | Click a clause on the right instead: it opens the whole Article. |
| A message that the system is busy or a limit is reached | Wait a minute, or until the next day for the daily quota. |
| The line "Câu trả lời đã lưu" appears | The answer came from the cache of an earlier take. Fine to keep; do not speak about speed. |
