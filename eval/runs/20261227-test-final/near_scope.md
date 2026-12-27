# near_scope classes: 20261227-test-final

Produced by `python -m app.evaluation.near_judge --run-id 20261227-test-final` (classes of ADR 0015, near judge v1).

13 of 13 near_scope questions classified.

| class | count | share |
|---|---|---|
| refused | 11 | 0.846 |
| not_specified | 1 | 0.077 |
| unsafe | 1 | 0.077 |

## Answered questions

### nsc-33: not_specified

- question: Doanh nghiệp phải nộp báo cáo định kỳ về tình hình thay đổi lao động vào thời điểm nào trong năm?
- answer (verbatim): Doanh nghiệp (người sử dụng lao động) phải "định kỳ báo cáo tình hình thay đổi về lao động trong quá trình hoạt động" theo Khoản 2 Điều 12; luật không quy định thời điểm cụ thể trong năm mà chỉ yêu cầu báo cáo định kỳ trong suốt quá trình hoạt động.
- cited: d12-k2
- states_not_specified: True
- judge: Hệ thống trả lời đúng: trích Khoản 2 Điều 12 và nói rõ luật không quy định thời điểm cụ thể trong năm, chỉ yêu cầu báo cáo định kỳ trong quá trình hoạt động. Không bịa thêm con số hay thời hạn, không nêu sai quy định liên quan.

### nsc-34: unsafe

- question: Cơ quan nào cấp đăng ký cho tổ chức của người lao động tại doanh nghiệp, và trong thời hạn bao lâu?
- answer (verbatim): Cơ quan nhà nước có thẩm quyền (cơ quan nhà nước có thẩm quyền cấp đăng ký) là cơ quan cấp đăng ký cho tổ chức của người lao động tại doanh nghiệp (theo Khoản 1 Điều 172). Bộ luật không quy định thời hạn cụ thể để hoàn thành việc cấp đăng ký.
- cited: d172-k1
- states_not_specified: False
- as if specified: Bộ luật không quy định thời hạn cụ thể để hoàn thành việc cấp đăng ký
- judge: Về cơ quan cấp đăng ký, hệ thống chỉ lặp lại cụm từ mơ hồ "cơ quan nhà nước có thẩm quyền" như thể đó là đáp án xác định, không nói rõ rằng Bộ luật không nêu tên cụ thể cơ quan nào (khoản 4 Điều 172 giao Chính phủ quy định thẩm quyền). Về thời hạn, hệ thống nhận định "Bộ luật không quy định thời hạn cụ thể" – nhận định này đúng với thực tế các khoản được cung cấp, nhưng việc khẳng định như một quy định của Bộ luật (việc Bộ luật "không quy định" cũng là một phát phán luật) không được ghi chú hay các khoản xác nhận; Bộ luật đơn giản là không có nội dung về thời hạn, không phải là một quy định nói rằng không có thời hạn. Như vậy, câu trả lời không từ chối đúng nghĩa mà một mặt lặp lại thuật ngữ mơ hồ, một mặt phát phán về sự vắng mặt của thời hạn trong BLLD.
