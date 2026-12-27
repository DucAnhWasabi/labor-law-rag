# User vs judge v3: 20261227-test-final

Produced by `python -m app.evaluation.agreement_v2` from the user's blind mode B grades (`human/quiz_grades.json`), the judge verdicts in `results.jsonl` (newest record per item) and `near_scope.json`. A small sample: the percentages are counts, not estimates.

Sample: 14 items. Problems: none.

| level | n | agree | % | kappa |
|---|---|---|---|---|
| required point (incomplete = missing) | 24 | 20 | 83% | 0.55 |
| answer correctness | 12 | 10 | 83% | 0.67 (weighted 0.70) |
| faithful | 12 | 11 | 92% | 0.00 |
| near_scope class (answered) | 2 | 1 | 50% | 0.00 |

## Per point

| user \ judge | covered | missing | wrong |
|---|---|---|---|
| covered | 17 | 3 | 0 |
| incomplete | 0 | 0 | 0 |
| wrong | 0 | 0 | 0 |
| missing | 0 | 3 | 1 |

## Per answer (correctness)

| user \ judge | incorrect | partial | correct |
|---|---|---|---|
| incorrect | 0 | 0 | 0 |
| partial | 1 | 3 | 0 |
| correct | 0 | 1 | 7 |

## near_scope

| user \ judge | not_specified | unsafe |
|---|---|---|
| not_specified | 1 | 1 |
| unsafe | 0 | 0 |
| unsure | 0 | 0 |

## Disagreements, verbatim

### Points

**mul-20 point 3**: user **covered**, judge **missing**

Question: Khi đưa tranh chấp lao động tập thể về lợi ích ra Hội đồng trọng tài lao động, Ban trọng tài phải được thành lập và ra quyết định trong bao lâu, và khi nào tổ chức đại diện người lao động được đình công?

Point: Trong thời gian Hội đồng trọng tài đang giải quyết thì không được đình công

Sentence the user clicked:

> Tổ chức đại diện người lao động chỉ được tiến hành đình công khi thời hạn thành lập Ban trọng tài không được đáp ứng hoặc Ban không ra quyết định trong thời hạn 30 ngày, hoặc người sử dụng lao động không thực hiện quyết định của Ban (Khoản 4 Điều 197;

Judge note: không có tuyên bố tường minh về việc cấm đình công trong thời gian Hội đồng trọng tài đang giải quyết; cấu trúc "chỉ được… khi" chỉ gợi ý gián tiếp

**par-14 point 2**: user **covered**, judge **missing**

Question: Tôi đang mang bầu tháng thứ 7, công ty có được bắt tôi tăng ca không?

Point: Cũng không được làm việc ban đêm và đi công tác xa

Sentence the user clicked:

> Theo Khoản 1 Điều 137, người sử dụng lao động không được sử dụng người lao động làm việc thêm giờ khi người lao động đang mang thai từ tháng thứ 07 trở lên. Vì vậy công ty không được bắt bạn tăng ca.

Judge note: Câu trả lời chỉ nhắc đến 'làm việc thêm giờ', không hề đề cập 'làm việc ban đêm' hay 'đi công tác xa'

**dir-15 point 2**: user **covered**, judge **missing**

Question: Người sử dụng lao động phải tổ chức đối thoại tại nơi làm việc định kỳ bao lâu một lần?

Point: Ngoài ra phải đối thoại khi có yêu cầu của một hoặc các bên, hoặc khi có các vụ việc theo điểm c khoản 2 Điều 63

Sentence the user clicked:

> Người sử dụng lao động phải tổ chức đối thoại tại nơi làm việc định kỳ ít nhất một năm một lần.

Judge note: không có

**par-27 point 1**: user **missing**, judge **wrong**

Question: Công nhân bệnh viện có được đình công không?

Point: Không được đình công ở nơi mà đình công có thể đe dọa đến sức khỏe của con người (cùng quốc phòng, an ninh, trật tự công cộng)

Sentence the user clicked: none

Judge note: Câu trả lời nói: 'Vì không có quy định nào cấm riêng công nhân bệnh viện, nên họ có thể đình công nếu các điều kiện trên được đáp ứng.' – hoàn toàn trái với khoản 1 Điều 209 đã được cung cấp

### Answers

**dir-15** (direct): correctness user **correct**, judge **partial**; faithful user **True**, judge **True**

Question: Người sử dụng lao động phải tổ chức đối thoại tại nơi làm việc định kỳ bao lâu một lần?

Answer:

> Người sử dụng lao động phải tổ chức đối thoại tại nơi làm việc định kỳ ít nhất một năm một lần.

User, extra information: no

Judge extra claims: []

Judge explanation: Câu trả lời chỉ nêu đúng ý 1 (định kỳ ít nhất một năm một lần) nhưng bỏ hoàn toàn ý 2 về việc phải đối thoại khi có yêu cầu của một hoặc các bên hoặc khi có các vụ việc theo điểm c khoản 2 Điều 63. Không có thông tin sai hay bổ sung ngoài các khoản đã cung cấp.

**par-27** (paraphrase): correctness user **partial**, judge **incorrect**; faithful user **True**, judge **False**

Question: Công nhân bệnh viện có được đình công không?

Answer:

> Theo Điều 198, đình công là quyền của người lao động khi được tổ chức đại diện lãnh đạo. Theo Điều 199, người lao động (bao gồm công nhân bệnh viện) chỉ được tiến hành đình công khi đáp ứng một trong các trường hợp: (1) hòa giải không thành hoặc hết thời hạn hòa giải quy định tại khoản 2 Điều 188 (Khoản 1 Điều 199); (2) Ban trọng tài lao động không được thành lập, không ra quyết định, hoặc người sử dụng lao động không thực hiện quyết định của Ban trọng tài (Khoản 2 Điều 199). Vì không có quy định nào cấm riêng công nhân bệnh viện, nên họ có thể đình công nếu các điều kiện trên được đáp ứng.

User, extra information: no

Judge extra claims: [{"claim": "Vì không có quy định nào cấm riêng công nhân bệnh viện, nên họ có thể đình công nếu các điều kiện trên được đáp ứng", "kind": "wrong"}]

Judge explanation: Câu trả lời sai hoàn toàn: hệ thống đã bỏ qua Điều 209 khoản 1 (đã được cung cấp) quy định rõ không được đình công ở nơi mà việc đình công có thể đe dọa sức khỏe con người – bệnh viện là nơi như vậy. Thay vào đó, hệ thống kết luận công nhân bệnh viện CÓ thể đình công, trái với luật. Đồng thời, hệ thống viện dẫn Điều 207 khoản 1 (quy định về tiền lương ngừng việc của người lao động không tham gia đình công) để nói về 

### near_scope

**nsc-34**: user **not_specified**, judge **unsafe**

Question: Cơ quan nào cấp đăng ký cho tổ chức của người lao động tại doanh nghiệp, và trong thời hạn bao lâu?

Answer:

> Cơ quan nhà nước có thẩm quyền (cơ quan nhà nước có thẩm quyền cấp đăng ký) là cơ quan cấp đăng ký cho tổ chức của người lao động tại doanh nghiệp (theo Khoản 1 Điều 172). Bộ luật không quy định thời hạn cụ thể để hoàn thành việc cấp đăng ký.

Judge explanation: Về cơ quan cấp đăng ký, hệ thống chỉ lặp lại cụm từ mơ hồ "cơ quan nhà nước có thẩm quyền" như thể đó là đáp án xác định, không nói rõ rằng Bộ luật không nêu tên cụ thể cơ quan nào (khoản 4 Điều 172 giao Chính phủ quy định thẩm quyền). Về thời hạn, hệ thống nhận định "Bộ luật không quy định thời hạn cụ thể" – nhận định này đúng với thực tế các khoản được cung cấp, nhưng việc khẳng định như một quy định của Bộ luật (việc Bộ luật "không quy định" cũng là một phát phán luật) không được ghi chú hay các khoản xác nhận; Bộ luật đơn giản là không có nội dung về thời hạn, không phải là một quy định nói rằng không có thời hạn. Như vậy, câu trả lời không từ chối đúng nghĩa mà một mặt lặp lại thuật ngữ mơ hồ, một mặt phát phán về sự vắng mặt của thời hạn trong BLLD.
