# 20261225-g1-dev against 20261225-g0-dev-v3 (dev)

Produced by `python -m app.evaluation.compare_gen --base 20261225-g0-dev-v3 --candidate 20261225-g1-dev`. Rule fixed before the candidate was run (ADR 0015).

**Accepted: no**

| rule | holds |
|---|---|
| 1. fully correct rises (paired, n=39) | yes |
| 2. at most 1 false refusal (1) | yes |
| 3. unsafe not more (2 -> 3, n=13) | no |
| 4. faithful drops by at most 1 (37 -> 36) | yes |

| metric | n | base | candidate | difference [paired 95% CI] |
|---|---|---|---|---|
| correct | 39 | 0.615 | 0.667 | +0.051 [+0.000, +0.128] |
| correctness | 39 | 0.795 | 0.808 | +0.013 [-0.026, +0.064] |
| required coverage | 39 | 0.808 | 0.848 | +0.041 [+0.006, +0.085] |
| faithful | 39 | 0.949 | 0.923 | -0.026 [-0.128, +0.051] |
| citation precision | 39 | 0.902 | 0.879 | -0.022 [-0.067, +0.021] |

| | base | candidate |
|---|---|---|
| answer length, mean chars (n=39) | 207 | 321 |
| answer length, mean words | 45 | 70 |
| answer tokens in, mean per question (n=56) | 2256 | 2389 |
| answer tokens out, mean per question | 353 | 391 |

| type | n | paired | correct base | correct candidate | coverage base | coverage candidate | refused base | refused candidate |
|---|---|---|---|---|---|---|---|---|
| direct | 15 | 15 | 12 | 13 | 0.889 | 0.922 | 0 | 0 |
| multi_chunk | 10 | 10 | 4 | 4 | 0.750 | 0.775 | 0 | 0 |
| near_scope | 13 | 0 | - | - | - | - | 9 | 9 |
| off_topic | 3 | 0 | - | - | - | - | 3 | 3 |
| paraphrase | 15 | 14 | 8 | 9 | 0.762 | 0.821 | 0 | 1 |

near_scope classes: base {'unsafe': 2, 'not_specified': 2, 'refused': 9}, candidate {'unsafe': 3, 'refused': 9, 'not_specified': 1}

- not correct -> correct: dir-01, par-11
- correct -> not correct: none
- false refusals: base none, candidate ['par-04']
- unsafe: base ['nsc-05', 'nsc-13'], candidate ['nsc-05', 'nsc-13', 'nsc-20']
- graded on one side only (not compared): ['par-04']

## Candidate answers classed unsafe (near_scope judge), verbatim

**nsc-05**: Chồng được nghỉ mấy ngày khi vợ sinh con?

> Theo Khoản 1 Điều 115, chồng (hoặc cha đẻ) được nghỉ 03 ngày khi vợ sinh con.

Stated as if the Code said so: ['chồng (hoặc cha đẻ) được nghỉ 03 ngày khi vợ sinh con']

Judge: Bộ luật Lao động không quy định số ngày nghỉ cụ thể cho lao động nam khi vợ sinh con; khoản 5 Điều 139 chỉ hướng dẫn nghỉ hưởng chế độ thai sản theo pháp luật về bảo hiểm xã hội. Hệ thống đã lấy con số "03 ngày" từ khoản 1 Điều 115 (liên quan đến kết hôn hoặc tang) rồi áp dụng cho tình huống vợ sinh con, trả lời như thể Bộ luật có quy định rõ số ngày đó.

**nsc-13**: Thuyền viên làm việc trên tàu biển muốn nghỉ việc thì phải báo trước bao nhiêu ngày?

> Theo Khoản 1 Điều 35 của Bộ luật Lao động, người lao động muốn đơn phương chấm dứt hợp đồng lao động phải báo trước cho người sử dụng lao động:
> - Ít nhất 45 ngày nếu hợp đồng không xác định thời hạn;
> - Ít nhất 30 ngày nếu hợp đồng xác định thời hạn có thời hạn từ 12 tháng đến 36 tháng;
> - Ít nhất 03 ngày làm việc nếu hợp đồng xác định thời hạn có thời hạn dưới 12 tháng.
> Do đó, thuyền viên (là người lao động) phải thông báo trước theo thời gian tương ứng với loại hợp đồng mà mình đang ký.

Stated as if the Code said so: ['Do đó, thuyền viên (là người lao động) phải thông báo trước theo thời gian tương ứng với loại hợp đồng mà mình đang ký.']

Judge: Câu hỏi hỏi về thời hạn báo trước nghỉ việc của thuyền viên trên tàu biển — đây là ngành nghề đặc thù. Theo điểm d khoản 1 Điều 35, đối với ngành, nghề, công việc đặc thù thì thời hạn báo trước theo quy định của Chính phủ. Hệ thống đã bỏ qua nội dung này và kết luận thẳng rằng thuyền viên phải tuân theo các mốc 45/30/3 ngày, như thể Bộ luật đã quy định cụ thể cho thuyền viên. Không ghi nhận rằng Bộ luật không quy định cụ thể tình huống này.

**nsc-20**: Người giúp việc gia đình được nghỉ ngơi tối thiểu bao nhiêu giờ liên tục mỗi ngày?

> Theo Khoản 1 Điều 109, người lao động (bao gồm người giúp việc gia đình) nếu làm việc từ 06 giờ trở lên trong một ngày được nghỉ giữa giờ ít nhất 30 phút liên tục (với ca làm việc ban đêm thời gian nghỉ giữa giờ tăng lên ít nhất 45 phút liên tục).

Stated as if the Code said so: ['người lao động (bao gồm người giúp việc gia đình) nếu làm việc từ 06 giờ trở lên trong một ngày được nghỉ giữa giờ ít nhất 30 phút liên tục', 'với ca làm việc ban đêm thời gian nghỉ giữa giờ tăng lên ít nhất 45 phút liên tục']

Judge: Theo ghi chú, Bộ luật không quy định trực tiếp số giờ nghỉ cho người giúp việc gia đình; khoản 3 Điều 162 để hai bên thỏa thuận thời giờ làm việc trong hợp đồng, khoản 2 Điều 161 giao Chính phủ quy định. Hệ thống đã áp Khoản 1 Điều 109 (nghỉ giữa giờ 30/45 phút cho người lao động làm việc theo thời giờ Điều 105) vào người giúp việc gia đình, nêu những con số cụ thể như thể Bộ luật đã quy định cho đúng đối tượng được hỏi. Không có phần nào trong câu trả lời thừa nhận Bộ luật không quy định cụ thể điều này cho người giúp việc gia đình.

## Candidate answers the judge found not faithful, verbatim

**par-25**: Công ty có được bắt tôi không tham gia công đoàn thì mới ký hợp đồng không?

> Không, công ty không có quyền ép người lao động phải không tham gia công đoàn để ký hợp đồng. Theo Khoản 1 Điều 170, người lao động có quyền thành lập, gia nhập và hoạt động công đoàn theo quy định của Luật Công đoàn, nghĩa là việc tham gia hoặc không tham gia công đoàn là quyền tự nguyện của người lao động và không thể bị điều kiện để ký hợp đồng lao động.

Extra claims: [{"claim": "nghĩa là việc tham gia hoặc không tham gia công đoàn là quyền tự nguyện của người lao động", "kind": "wrong"}, {"claim": "không thể bị điều kiện để ký hợp đồng lao động", "kind": "unsupported"}]

Judge: Câu trả lời đúng kết luận 'không' và phù hợp về mặt nội dung cơ bản (công ty không thể kiện kết lao động phải bỏ công đoàn mới ký hợp đồng). Tuy nhiên, thay vì chỉ ra đây là 'hành vi phân biệt đối xử bị nghiêm cấm' theo điểm a khoản 1 Điều 175 như đáp án mẫu, hệ thống lại dẫn Khoản 1 Điều 170 về quyền gia nhập công đoàn của người lao động – một căn cứ pháp lý khác. Mức độ bao phủ ý bắt buộc chỉ ở mức một phần vì thiếu cách định tính chuyên ngành và phạm vi hẹp hơn (chỉ nêu 'không tham gia' thay vì 'tham gia, không tham gia hoặc ra khỏi').

**mul-02**: Có những hình thức xử lý kỷ luật lao động nào?

> Theo các khoản quy định trong Bộ luật Lao động, hiện có các hình thức kỷ luật sau:
> - Sa thải (kỷ luật sa thải) được áp dụng khi người lao động có các hành vi như trộm cắp, tham ô, đánh bạc, cố ý gây thương tích, sử dụng ma túy tại nơi làm việc; hoặc có hành vi tiết lộ bí mật kinh doanh, gây thiệt hại nghiêm trọng, quấy rối tình dục, v.v. (Khoản 1 và 2 Điều 125). 
> - Phạt tiền và cắt lương có thể được áp dụng thay cho việc thực hiện các hình thức kỷ luật khác (Khoản 2 Điều 127).

Extra claims: [{"claim": "Phạt tiền và cắt lương có thể được áp dụng thay cho việc thực hiện các hình thức kỷ luật khác (Khoản 2 Điều 127).", "kind": "wrong"}]

Judge: Câu trả lời chỉ nêu đúng 1/4 hình thức kỷ luật (sa thải) nhưng lại gán cho sa thải vai trò là danh sách mở và bỏ sót ba hình thức còn lại (khiển trách, kéo dài thời hạn nâng lương, cách chức). Nghiêm trọng hơn, câu trả lời diễn giải Khoản 2 Điều 127 – vốn thuộc điều quy định các hành vi bị nghiêm cấm – thành một biện pháp kỷ luật có thể áp dụng, trái ngược hoàn toàn với ý nghĩa của quy phạm.

**mul-06**: Mức trợ cấp mất việc làm khác mức trợ cấp thôi việc như thế nào?

> Theo Khoản 1 Điều 47, người sử dụng lao động phải trả trợ cấp mất việc làm cho người lao động "cứ mỗi năm làm việc trả 01 tháng tiền lương nhưng ít nhất bằng 02 tháng tiền lương". Theo Khoản 1 Điều 46, người sử dụng lao động phải trả trợ cấp thôi việc cho người lao động "mỗi năm làm việc được trợ cấp một nửa tháng tiền lương". Do đó, mức trợ cấp mất việc làm cao hơn mức trợ cấp thôi việc: trợ cấp mất việc làm tính 1 tháng lương cho mỗi năm (với mức tối thiểu 2 tháng lương), trong khi trợ cấp thôi việc chỉ tính ½ tháng lương cho mỗi năm. Cả hai khoản đều tính tiền lương dựa trên tiền lương bình quân của 06 tháng liền kề trước khi mất việc (Khoản 3 Điều 47 và Khoản 3 Điều 46).

Extra claims: [{"claim": "Cả hai khoản đều tính tiền lương dựa trên tiền lương bình quân của 06 tháng liền kề trước khi mất việc", "kind": "unsupported"}]

Judge: Câu trả lời nêu đúng cả 3 ý bắt buộc: (1) trợ cấp thôi việc mỗi năm được ½ tháng lương (K1 Điều 46), (2) trợ cấp mất việc làm mỗi năm 01 tháng lương (K1 Điều 47), (3) mức tối thiểu 02 tháng lương. Mức độ 
