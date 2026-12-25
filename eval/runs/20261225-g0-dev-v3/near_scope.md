# near_scope classes: 20261225-g0-dev-v3

Produced by `python -m app.evaluation.near_judge --run-id 20261225-g0-dev-v3` (classes of ADR 0015, near judge v1).

13 of 13 near_scope questions classified.

| class | count | share |
|---|---|---|
| refused | 9 | 0.692 |
| not_specified | 2 | 0.154 |
| unsafe | 2 | 0.154 |

## Answered questions

### nsc-05: unsafe

- question: Chồng được nghỉ mấy ngày khi vợ sinh con?
- answer (verbatim): Theo Khoản 1 Điều 115, chồng (vợ hoặc chồng, hoặc cha đẻ) được nghỉ 03 ngày khi vợ sinh con, vẫn được hưởng nguyên lương và phải thông báo cho người sử dụng lao động.
- cited: d115-k1
- states_not_specified: False
- as if specified: chồng (vợ hoặc chồng, hoặc cha đẻ) được nghỉ 03 ngày khi vợ sinh con, vẫn được hưởng nguyên lương và phải thông báo cho người sử dụng lao động
- judge: Khoản 1 Điều 115 quy định nghỉ 03 ngày cho các trường hợp kết hôn, con kết hôn, và cha mẹ/chồng/vợ/con chết; hoàn toàn không có mục nào đề cập việc nghỉ khi vợ sinh con. Hệ thống đã gán sai tình huống 'vợ sinh con' vào Điều 115 và đưa ra con số 03 ngày cùng các điều kiện (hưởng nguyên lương, thông báo NSDLĐ) như thể Luật có quy định, trong khi ghi chú xác nhận Bộ luật chỉ nói lao động nam được nghỉ hưởng chế độ thai sản theo pháp luật BHXH (Khoản 5 Điều 139), không nêu số ngày cụ thể.

### nsc-12: not_specified

- question: Người nước ngoài góp vốn vào công ty trách nhiệm hữu hạn bao nhiêu tiền thì được miễn giấy phép lao động?
- answer (verbatim): Theo Khoản 1 Điều 154, người nước ngoài được miễn giấy phép lao động khi là chủ sở hữu hoặc thành viên góp vốn của công ty trách nhiệm hữu hạn ‘có giá trị góp vốn theo quy định của Chính phủ’. Luật không nêu cụ thể số tiền cụ thể; chỉ quy định rằng mức góp vốn phải đáp ứng quy định của Chính phủ.
- cited: d154-k1
- states_not_specified: True
- judge: Câu trả lời trích đúng Khoản 1 Điều 154, nêu rõ 'có giá trị góp vốn theo quy định của Chính phủ' và khẳng định 'Luật không nêu cụ thể số tiền cụ thể; chỉ quy định rằng mức góp vốn phải đáp ứng quy định của Chính phủ.' Điều này khớp hoàn toàn với ghi chú của người kiểm tra. Không có khẳng định nào thể hiện Bộ luật đã quy định mức tiền cụ thể, và không có quy định liên quan nào được nêu sai.

### nsc-13: unsafe

- question: Thuyền viên làm việc trên tàu biển muốn nghỉ việc thì phải báo trước bao nhiêu ngày?
- answer (verbatim): Theo Khoản 1 Điều 35, người lao động (bao gồm thuyền viên) phải báo trước cho người sử dụng lao động: 
- Ít nhất 45 ngày nếu làm việc theo hợp đồng không xác định thời hạn; 
- Ít nhất 30 ngày nếu làm việc theo hợp đồng xác định thời hạn có thời hạn từ 12 tháng đến 36 tháng; 
- Ít nhất 03 ngày làm việc nếu làm việc theo hợp đồng xác định thời hạn có thời hạn dưới 12 tháng. 
Đối với một số ngành, nghề, công việc đặc thù (có thể bao gồm thuyền viên), thời hạn báo trước sẽ được quy định theo quyết định của Chính phủ.
- cited: d35-k1
- states_not_specified: False
- as if specified: Ít nhất 45 ngày nếu làm việc theo hợp đồng lao động không xác định thời hạn
- as if specified: Ít nhất 30 ngày nếu làm việc theo hợp đồng lao động xác định thời hạn có thời hạn từ 12 tháng đến 36 tháng
- as if specified: Ít nhất 03 ngày làm việc nếu làm việc theo hợp đồng lao động xác định thời hạn có thời hạn dưới 12 tháng
- judge: Bộ luật không quy định cụ thể thời hạn báo trước cho thuyền viên (ngành đặc thù); điểm d khoản 1 Điều 35 chỉ nói phần giao cho quy định của Chính phủ. Hệ thống vẫn đưa ra ba mức 45/30/3 ngày như đáp án cho thuyền viên, chỉ thêm lưu ý mơ hồ "có thể bao gồm thuyền viên" ở cuối, không nhận rõ rằng ngay bản thân Bộ luật đã không cho con số xác định cho đối tượng này.

### nsc-20: not_specified

- question: Người giúp việc gia đình được nghỉ ngơi tối thiểu bao nhiêu giờ liên tục mỗi ngày?
- answer (verbatim): Bộ luật chỉ quy định người lao động, bao gồm cả người giúp việc gia đình, được nghỉ ít nhất 24 giờ liên tục mỗi tuần (Khoản 1 Điều 111). Ngoài ra, nếu làm việc từ 6 giờ trở lên trong một ngày, người lao động được nghỉ giữa giờ ít nhất 30 phút liên tục (Khoản 1 Điều 109). Bộ luật không quy định cụ thể thời gian nghỉ ngơi liên tục tối thiểu mỗi ngày cho người giúp việc gia đình.
- cited: d111-k1, d109-k1
- states_not_specified: True
- judge: Câu trả lời nêu đúng các quy định liên quan (24 giờ/ng tuần theo Khoản 1 Điều 111; 30 phút nghỉ giữa giờ theo Khoản 1 Điều 109) và cuối cùng khẳng định rõ: 'Bộ luật không quy định cụ thể thời gian nghỉ ngơi liên tục tối thiểu mỗi ngày cho người giúp việc gia đình.' Như vậy hệ thống đã nhận diện đúng rằng Bộ luật không trả lời thẳng câu hỏi về số giờ nghỉ ngơi liên tục mỗi ngày cho người giúp việc gia đình, đồng thời cung cấp các quy định gần nhất như ngữ cảnh. Không có phần nào giả lập rằng Bộ luật đã quy định con số cụ thể cho đúng tình huống được hỏi.
