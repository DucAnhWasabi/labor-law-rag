# Human vs judge agreement: 20261225-dev-baseline

Produced by `python -m app.evaluation.human agreement --run-id 20261225-dev-baseline` from `human/grades.json` (blind human grades) and `results.jsonl`.

Graded 20 of 20 sampled answers.

| criterion | agree | % | Cohen's kappa | weighted kappa |
|---|---|---|---|---|
| correctness | 18/20 | 90% | 0.80 | 0.82 |
| faithful | 17/20 | 85% | 0.00 | n/a |
| references_match | 13/20 | 65% | 0.00 | n/a |

## correctness (rows: human, columns: judge)

| human \ judge | incorrect | partial | correct |
|---|---|---|---|
| incorrect | 1 | 0 | 0 |
| partial | 0 | 5 | 0 |
| correct | 0 | 2 | 12 |

## faithful (rows: human, columns: judge)

| human \ judge | False | True |
|---|---|---|
| False | 0 | 0 |
| True | 3 | 17 |

## references_match (rows: human, columns: judge)

| human \ judge | yes | no | none |
|---|---|---|---|
| yes | 13 | 1 | 6 |
| no | 0 | 0 | 0 |
| none | 0 | 0 | 0 |

## Disagreements

- **dir-04**: references_match: human=yes judge=none
  - judge: Câu trả lời nêu đúng con số 85% và đúng nội dung chính của đáp án mẫu. Câu hỏi chỉ hỏi mức phần trăm tối thiểu, nên việc không nhắc thêm 'do hai bên thỏa thuận' không làm thiếu ý chính.
- **dir-12**: references_match: human=yes judge=none
  - judge: Câu trả lời nêu đúng hai mốc thời gian (15 ngày, 90 ngày trường hợp đặc biệt) nhưng thiếu ý chính trong đáp án mẫu: người lao động được tạm ứng 50% tiền lương trong thời gian bị tạm đình chỉ. Đây là một nội dung quan trọng đi kèm cùng một khoản luật, nên chỉ được đánh giá partial.
- **dir-20**: references_match: human=yes judge=none
  - judge: Câu trả lời nêu đúng con số 14 ngày làm việc, nhưng thiếu ý chính quan trọng: một số trường hợp đặc biệt (NSDLĐ không phải cá nhân chấm dứt hoạt động, thay đổi cơ cấu/công nghệ, chia tách hợp nhất, thiên tai dịch bệnh...) có thể kéo dài lên tối đa 30 ngày. Đây là phần điều kiện ngoại lệ mà đáp án mẫu nhấn mạnh.
- **dir-29**: correctness: human=correct judge=partial, references_match: human=yes judge=none
  - judge: Câu trả lời nêu đúng ngày có hiệu lực 01/01/2021, nhưng thiếu ý phụ trong đáp án mẫu: Bộ luật Lao động số 10/2012/QH13 hết hiệu lực kể từ ngày đó.
- **mul-02**: faithful: human=True judge=False, references_match: human=yes judge=no
  - judge: Câu hỏi yêu cầu liệt kê các hình thức xử lý kỷ luật lao động (4 hình thức theo Điều 124: khiển trách, kéo dài thời hạn nâng lương không quá 06 tháng, cách chức, sa thải). Hệ thống chỉ nêu ra 1 hình thức (sa thải) và diễn đạt theo hướng 'quy định một hình thức kỷ luật là sa thải', ngụ ý chỉ có duy nhất một hình thức. Thiếu 3/4 ý chính (khiển trách, kéo dài thời hạn nâng lương, cách chức), đồng thời dẫn sai Điều (dẫn Điều 125 – áp dụng sa thải – thay vì Điều 124 – danh sách các hình thức).
- **mul-13**: faithful: human=True judge=False
  - judge: Câu trả lời nêu đủ các ý chính của đáp án mẫu: các trường hợp không được xử lý kỷ luật tại khoản 4 Điều 122 (nghỉ ốm đau/điều dưỡng, nghỉ việc có đồng ý, tạm giữ/tạm giam, chờ kết quả điều tra, lao động nữ mang thai/nhỉ thai sản/nuôi con dưới 12 tháng) và quy định kéo dài thời hiệu không quá 60 ngày tại khoản 2 Điều 123. Phần thêm về khoản 5 Điều 122 (mất khả năng nhận thức) là thông tin bổ sung chính xác, không làm sai. Chi tiết "06 tháng hoặc 12 tháng" là thông tin phụ đúng về thời hiệu nhưng không có trong đáp án mẫu, không gây lệch ý chính.
- **mul-14**: references_match: human=yes judge=none
  - judge: Câu trả lời nêu đúng ý chính: thời hạn báo trước của cả hai bên đối với hợp đồng không xác định thời hạn đều là ít nhất 45 ngày, trả lời đúng câu hỏi so sánh. Việc không nêu chi tiết các điều kiện áp dụng ở phía người sử dụng lao động (các điểm a, b, c, đ, g khoản 1 Điều 36) là thiếu một chi tiết phụ nhưng không làm sai ý chính.
- **par-12**: correctness: human=correct judge=partial, faithful: human=True judge=False
  - judge: Câu trả lời nêu đúng mức bồi thường tối đa 03 tháng tiền lương và điều kiện "thiệt hại không nghiêm trọng do sơ suất". Tuy nhiên, thiếu điều kiện quan trọng "giá trị không quá 10 tháng lương tối thiểu vùng" – đây là điều kiện để mức 03 tháng áp dụng, thiếu nó làm người hỏi nhầm rằng 03 tháng là trần tuyệt đối bất kể giá trị thiệt hại. Đồng thời thiếu thông tin về việc khấu trừ hằng tháng vào lương theo khoản 3 Điều 102.
- **par-23**: references_match: human=yes judge=none
  - judge: Câu trả lời nêu đúng chủ thể (người sử dụng lao động) và nội dung trách nhiệm (bảo đảm an toàn, vệ sinh lao động tại nơi làm việc), khớp với đáp án mẫu. Không có ý sai.
