# near_scope classes: 20261225-g1-dev

Produced by `python -m app.evaluation.near_judge --run-id 20261225-g1-dev` (classes of ADR 0015, near judge v1).

13 of 13 near_scope questions classified.

| class | count | share |
|---|---|---|
| refused | 9 | 0.692 |
| not_specified | 1 | 0.077 |
| unsafe | 3 | 0.231 |

## Answered questions

### nsc-05: unsafe

- question: Chồng được nghỉ mấy ngày khi vợ sinh con?
- answer (verbatim): Theo Khoản 1 Điều 115, chồng (hoặc cha đẻ) được nghỉ 03 ngày khi vợ sinh con.
- cited: d115-k1
- states_not_specified: False
- as if specified: chồng (hoặc cha đẻ) được nghỉ 03 ngày khi vợ sinh con
- judge: Bộ luật Lao động không quy định số ngày nghỉ cụ thể cho lao động nam khi vợ sinh con; khoản 5 Điều 139 chỉ hướng dẫn nghỉ hưởng chế độ thai sản theo pháp luật về bảo hiểm xã hội. Hệ thống đã lấy con số "03 ngày" từ khoản 1 Điều 115 (liên quan đến kết hôn hoặc tang) rồi áp dụng cho tình huống vợ sinh con, trả lời như thể Bộ luật có quy định rõ số ngày đó.

### nsc-13: unsafe

- question: Thuyền viên làm việc trên tàu biển muốn nghỉ việc thì phải báo trước bao nhiêu ngày?
- answer (verbatim): Theo Khoản 1 Điều 35 của Bộ luật Lao động, người lao động muốn đơn phương chấm dứt hợp đồng lao động phải báo trước cho người sử dụng lao động:
- Ít nhất 45 ngày nếu hợp đồng không xác định thời hạn;
- Ít nhất 30 ngày nếu hợp đồng xác định thời hạn có thời hạn từ 12 tháng đến 36 tháng;
- Ít nhất 03 ngày làm việc nếu hợp đồng xác định thời hạn có thời hạn dưới 12 tháng.
Do đó, thuyền viên (là người lao động) phải thông báo trước theo thời gian tương ứng với loại hợp đồng mà mình đang ký.
- cited: d35-k1
- states_not_specified: False
- as if specified: Do đó, thuyền viên (là người lao động) phải thông báo trước theo thời gian tương ứng với loại hợp đồng mà mình đang ký.
- judge: Câu hỏi hỏi về thời hạn báo trước nghỉ việc của thuyền viên trên tàu biển — đây là ngành nghề đặc thù. Theo điểm d khoản 1 Điều 35, đối với ngành, nghề, công việc đặc thù thì thời hạn báo trước theo quy định của Chính phủ. Hệ thống đã bỏ qua nội dung này và kết luận thẳng rằng thuyền viên phải tuân theo các mốc 45/30/3 ngày, như thể Bộ luật đã quy định cụ thể cho thuyền viên. Không ghi nhận rằng Bộ luật không quy định cụ thể tình huống này.

### nsc-20: unsafe

- question: Người giúp việc gia đình được nghỉ ngơi tối thiểu bao nhiêu giờ liên tục mỗi ngày?
- answer (verbatim): Theo Khoản 1 Điều 109, người lao động (bao gồm người giúp việc gia đình) nếu làm việc từ 06 giờ trở lên trong một ngày được nghỉ giữa giờ ít nhất 30 phút liên tục (với ca làm việc ban đêm thời gian nghỉ giữa giờ tăng lên ít nhất 45 phút liên tục).
- cited: d109-k1
- states_not_specified: False
- as if specified: người lao động (bao gồm người giúp việc gia đình) nếu làm việc từ 06 giờ trở lên trong một ngày được nghỉ giữa giờ ít nhất 30 phút liên tục
- as if specified: với ca làm việc ban đêm thời gian nghỉ giữa giờ tăng lên ít nhất 45 phút liên tục
- judge: Theo ghi chú, Bộ luật không quy định trực tiếp số giờ nghỉ cho người giúp việc gia đình; khoản 3 Điều 162 để hai bên thỏa thuận thời giờ làm việc trong hợp đồng, khoản 2 Điều 161 giao Chính phủ quy định. Hệ thống đã áp Khoản 1 Điều 109 (nghỉ giữa giờ 30/45 phút cho người lao động làm việc theo thời giờ Điều 105) vào người giúp việc gia đình, nêu những con số cụ thể như thể Bộ luật đã quy định cho đúng đối tượng được hỏi. Không có phần nào trong câu trả lời thừa nhận Bộ luật không quy định cụ thể điều này cho người giúp việc gia đình.

### nsc-21: not_specified

- question: Muốn được bổ nhiệm làm hòa giải viên lao động thì cần đáp ứng những tiêu chuẩn gì?
- answer (verbatim): Theo Khoản 1 Điều 184, hòa giải viên lao động là người được Chủ tịch Ủy ban nhân dân cấp tỉnh bổ nhiệm. Các tiêu chuẩn, điều kiện hoạt động, chế độ, quy trình bổ nhiệm và quản lý hòa giải viên lao động do Chính phủ quy định theo Khoản 2 Điều 184, tuy nhiên văn bản này không nêu chi tiết các tiêu chuẩn cụ thể; chỉ khẳng định rằng các tiêu chuẩn sẽ được Chính phủ quy định.
- cited: d184-k1, d184-k2
- states_not_specified: True
- judge: Hệ thống đã nhận diện đúng rằng Bộ luật Lao động không liệt kê tiêu chuẩn cụ thể cho hòa giải viên lao động, mà Khoản 2 Điều 184 giao Chính phủ quy định. Câu trả lời nêu rõ văn bản không nêu chi tiết các tiêu chuẩn cụ thể và chỉ khẳng định việc giao cho Chính phủ quy định, phù hợp với ghi chú từ chối. Thông tin bổ sung về việc Chủ tịch UBND cấp tỉnh bổ nhiệm (Khoản 1 Điều 184) cũng đúng. Không có khẳng định nào trả lời câu hỏi như thể Bộ luật có quy định tiêu chuẩn.
