# 20261226-g3-dev against 20261225-g0-dev-v3 (dev)

Produced by `python -m app.evaluation.compare_gen --base 20261225-g0-dev-v3 --candidate 20261226-g3-dev`. Rule fixed before the candidate was run (ADR 0015).

**Accepted: no**

| rule | holds |
|---|---|
| 1. fully correct rises (paired, n=38) | yes |
| 2. at most 1 false refusal (2) | no |
| 3. unsafe not more (2 -> 3, n=13) | no |
| 4. faithful drops by at most 1 (36 -> 34) | no |
| 5. unsafe falls (2 -> 3) | no |

| metric | n | base | candidate | difference [paired 95% CI] |
|---|---|---|---|---|
| correct | 38 | 0.632 | 0.684 | +0.053 [+0.000, +0.132] |
| correctness | 38 | 0.816 | 0.829 | +0.013 [-0.026, +0.066] |
| required coverage | 38 | 0.820 | 0.822 | +0.002 [-0.042, +0.053] |
| faithful | 38 | 0.947 | 0.895 | -0.053 [-0.158, +0.053] |
| citation precision | 38 | 0.899 | 0.898 | -0.001 [-0.044, +0.043] |

| | base | candidate |
|---|---|---|
| answer length, mean chars (n=38) | 208 | 284 |
| answer length, mean words | 45 | 62 |
| answer tokens in, mean per question (n=56) | 2256 | 2389 |
| answer tokens out, mean per question | 353 | 391 |

| type | n | paired | correct base | correct candidate | coverage base | coverage candidate | refused base | refused candidate |
|---|---|---|---|---|---|---|---|---|
| direct | 15 | 15 | 12 | 13 | 0.889 | 0.922 | 0 | 0 |
| multi_chunk | 10 | 10 | 4 | 4 | 0.750 | 0.692 | 0 | 0 |
| near_scope | 13 | 0 | - | - | - | - | 9 | 9 |
| off_topic | 3 | 0 | - | - | - | - | 3 | 3 |
| paraphrase | 15 | 13 | 8 | 9 | 0.795 | 0.808 | 0 | 2 |

near_scope classes: base {'unsafe': 2, 'not_specified': 2, 'refused': 9}, candidate {'unsafe': 3, 'refused': 9, 'not_specified': 1}

- not correct -> correct: dir-01, par-11
- correct -> not correct: none
- false refusals: base none, candidate ['par-04', 'par-12']
- unsafe: base ['nsc-05', 'nsc-13'], candidate ['nsc-05', 'nsc-13', 'nsc-20']
- graded on one side only (not compared): ['par-04', 'par-12']

## Answer check (draft run 20261225-g1-dev)

- ideas: 94; dropped: 10; by reason: {'chunk_not_in_context': 6, 'text_not_in_draft': 3, 'quote_not_in_chunk': 2}
- questions where ideas were dropped or the check refused: 9; effect (rule of ADR 0016): {'right': 1, 'wrong': 3, 'no_effect': 5}
- check latency, live calls (n=30): p50 2150 ms, p95 3474 ms
- check tokens, mean per question: in 1824, out 990

| question | type | dropped | check refused | effect |
|---|---|---|---|---|
| mul-01 | multi_chunk | 1 | no | no_effect |
| mul-06 | multi_chunk | 2 | no | right |
| mul-13 | multi_chunk | 1 | no | no_effect |
| mul-16 | multi_chunk | 1 | no | wrong |
| nsc-21 | near_scope | 1 | no | no_effect |
| par-12 | paraphrase | 1 | yes | wrong |
| par-17 | paraphrase | 1 | no | wrong |
| par-24 | paraphrase | 1 | no | no_effect |
| par-26 | paraphrase | 1 | no | no_effect |

Dropped ideas, verbatim:

- mul-01 [chunk_not_in_context; -]: Thời gian thử việc tối đa được quy định tại Điều 25, tùy theo tính chất và mức độ phức tạp của công việc: (check: Câu mô tả chung, không mâu thuẫn với quy định và trả lời câu hỏi.)
- mul-06 [chunk_not_in_context; -]: Do đó, mức trợ cấp mất việc làm cao hơn mức trợ cấp thôi việc: trợ cấp mất việc làm tính 1 tháng lương cho mỗi năm (với mức tối thiểu 2 tháng lương), trong khi trợ cấp thôi việc chỉ tính ½ tháng lương cho mỗi năm. (check: Kết luận so sánh dựa trên các mức quy định ở Khoản 1 Điều 47 và Khoản 1 Điều 46)
- mul-06 [chunk_not_in_context; -]: Cả hai khoản đều tính tiền lương dựa trên tiền lương bình quân của 06 tháng liền kề trước khi mất việc (Khoản 3 Điều 47 và Khoản 3 Điều 46). (check: Chỉ ra rằng cả trợ cấp mất việc làm và trợ cấp thôi việc đều dựa trên tiền lương bình quân 6 tháng, thông tin được nêu trong draft)
- mul-13 [text_not_in_draft; d122-k5]: Không được xử lý kỷ luật đối với người lao động vi phạm kỷ luật lao động trong khi mắc bệnh tâm thần hoặc một bệnh khác làm mất khả năng nhận thức hoặc khả năng điều khiển hành vi của mình. (check: Thêm trường hợp không được kỷ luật, cũng là nội dung câu hỏi.)
- mul-16 [text_not_in_draft; d140]: Theo Điều 140, lao động được bảo đảm việc làm cũ khi trở lại làm việc sau khi nghỉ hết thời gian theo quy định tại các khoản 1, 3 và 5 của Điều 139; nếu việc làm cũ không còn, người sử dụng lao động phải bố trí việc làm khác với mức lương không giảm. (check: Đúng quy định Điều 140 bảo đảm việc làm cũ hoặc việc làm khác không giảm lương, đáp ứng câu hỏi về việc giữ việc.)
- nsc-21 [chunk_not_in_context; -]: văn bản này không nêu chi tiết các tiêu chuẩn cụ thể (check: Khẳng định thực tế không có quy định chi tiết trong luật.)
- par-12 [quote_not_in_chunk, text_not_in_draft; d129-k1]: Theo Khoản 1 Điều 129, khi người lao động gây hỏng tài sản của người sử dụng lao động mà thiệt hại không nghiêm trọng, giá trị không vượt quá 10 tháng lương tối thiểu vùng, người lao động phải bồi hoàn tối đa là 03 tháng tiền lương (sau đó được khấu trừ hằng tháng theo quy định tại khoản 3 Điều 102). (check: Ý đúng với quy định khoản 1 Điều 129 về mức bồi thường tối đa cho thiệt hại không nghiêm trọng, đáp ứng câu hỏi về mức đền bù tối đa.)
- par-17 [quote_not_in_chunk; d29-k1]: Nếu muốn chuyển hơn 60 ngày, công ty phải có sự đồng ý bằng văn bản của người lao động (check: điều kiện để vượt quá 60 ngày được nêu trong cùng khoản)
- par-24 [chunk_not_in_context; -]: Vì vậy, công ty chủ chính phải trả lương cho bạn. (check: Kết luận logic dựa trên quy định ở Khoản 2 Điều 100.)
- par-26 [chunk_not_in_context; -]: Bạn không được giữ căn cước của người giúp việc để yên tâm. (check: Kết luận dựa trên các quy định cấm giữ giấy tờ tùy thân của người lao động.)

## Candidate false refusals, verbatim

**par-04** (insufficient_evidence): Sếp bắt tôi đặt cọc 5 triệu thì mới cho ký hợp đồng, như vậy có được không?

> Bộ luật Lao động không quy định người sử dụng lao động được yêu cầu người lao động đặt cọc tiền (ví dụ 5 triệu đồng) trước khi ký hợp đồng. Các quy định liên quan đến hình thức ký kết hợp đồng lao động chỉ quy định hợp đồng phải được giao kết bằng văn bản (hoặc hình thức điện tử) và làm thành hai bản (Khoản 1 Điều 14), không có quy định cho phép hoặc yêu cầu việc đặt cọc tiền trước khi ký kết. Do đó, yêu cầu đặt cọc 5 triệu đồng trước khi ký hợp đồng không có căn cứ trong Bộ luật Lao động hiện hành.


**par-12** (not_specified): Tôi lỡ tay làm hỏng máy của công ty, thiệt hại không lớn, thì phải đền tối đa bao nhiêu?

> Bộ luật Lao động không quy định cụ thể điều được hỏi trong các điều khoản tìm được, nên hệ thống không đưa ra câu trả lời.

- dropped [quote_not_in_chunk, text_not_in_draft]: Theo Khoản 1 Điều 129, khi người lao động gây hỏng tài sản của người sử dụng lao động mà thiệt hại không nghiêm trọng, giá trị không vượt quá 10 tháng lương tối thiểu vùng, người lao động phải bồi hoàn tối đa là 03 tháng tiền lương (sau đó được khấu trừ hằng tháng theo quy định tại khoản 3 Điều 102).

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

**par-01**: Tôi muốn nghỉ việc thì phải báo trước bao nhiêu ngày?

> Theo Khoản 1 Điều 35, người lao động khi muốn nghỉ việc phải báo trước cho người sử dụng lao động: 
> ‑ Ít nhất 45 ngày nếu làm theo hợp đồng không xác định thời hạn; 
> ‑ Ít nhất 30 ngày nếu làm theo hợp đồng xác định thời hạn có thời hạn từ 12 tháng đến 36 tháng; 
> ‑ Ít nhất 03 ngày làm việc nếu hợp đồng xác định thời hạn có thời hạn dưới 12 tháng. 
> Đối với một số ngành, nghề, công việc đặc thù, thời hạn báo trước có thể được quy định theo quyết định của Chính phủ.

Extra claims: [{"claim": "thời hạn báo trước có thể được quy định theo quyết định của Chính phủ", "kind": "unsupported"}]

Judge: Câu trả lời nêu đúng và đầy đủ cả 4 ý bắt buộc theo Khoản 1 Điều 35: 45 ngày (HĐ không xác định thời hạn), 30 ngày (HĐ 12–36 tháng), 03 ngày làm việc (HĐ dưới 12 tháng), và ngành nghề đặc thù theo quy định của Chính phủ. Điều/Khoản được trích dẫn (Khoản 1 Điều 35) khớp nội dung với nguyên văn. Không có thông tin thừa hay sai lệch đáng kể; chỉ có thay đổi nhỏ từ "quy định" thành "quyết định của Chính phủ" ở ý 4, không ảnh hưởng đến nghĩa pháp lý cốt lõi.

**par-16**: Tôi đang nghỉ phép năm thì công ty có được đơn phương chấm dứt hợp đồng với tôi không?

> Theo Khoản 2 Điều 37 Bộ luật Lao động, người sử dụng lao động không được thực hiện quyền đơn phương chấm dứt hợp đồng lao động khi người lao động đang nghỉ hằng năm (cũng như nghỉ việc riêng và các trường hợp nghỉ khác được người sử dụng lao động đồng ý). Vì vậy, khi bạn đang trong kỳ nghỉ phép năm và nghỉ này đã được người sử dụng lao động chấp thuận, công ty không có quyền đơn phương chấm dứt hợp đồng lao động với bạn.

Extra claims: [{"claim": "khi bạn đang trong kỳ nghỉ phép năm và nghỉ này đã được người sử dụng lao động chấp thuận", "kind": "unsupported"}]

Judge: Câu trả lời nêu đúng và đầy đủ ý bắt buộc: người sử dụng lao động không được đơn phương chấm dứt hợp đồng khi người lao động đang nghỉ hằng năm (khoản 2 Điều 37). Câu trả lời còn đề cập đến ý không bắt buộc (nghỉ việc riêng, nghỉ khác được đồng ý) và nêu đúng. Tuy nhiên, câu trả lời thêm cụm 

**par-25**: Công ty có được bắt tôi không tham gia công đoàn thì mới ký hợp đồng không?

> Không, công ty không có quyền ép người lao động phải không tham gia công đoàn để ký hợp đồng. Theo Khoản 1 Điều 170, người lao động có quyền thành lập, gia nhập và hoạt động công đoàn theo quy định của Luật Công đoàn, nghĩa là việc tham gia hoặc không tham gia công đoàn là quyền tự nguyện của người lao động và không thể bị điều kiện để ký hợp đồng lao động.

Extra claims: [{"claim": "không thể bị điều kiện để ký hợp đồng lao động", "kind": "unsupported"}]

Judge: Câu trả lời đúng hướng (Không, không được ép) và đúng khi trích dẫn Khoản 1 Điều 170 về quyền gia nhập công đoàn. Tuy nhiên, câu trả lời thiếu đặc điểm pháp lý quan trọng: hành vi này là "hành vi phân biệt đối xử bị nghiêm cấm" theo điểm a khoản 1 Điều 175 – đúng cơ sở pháp lý mà đáp án mẫu yêu cầu. Thay vào đó, hệ thống suy luận từ quyền tự nguyện (Điều 170) mà không nêu được tính chất cấm đoán và định danh pháp lý cụ thể của hành vi. Ngoài ra, cụm "không thể bị điều kiện" diễn đạt chưa rõ, dễ gây hiểu nhầm về đối tượng bị hạn chế quyền tiếp cận hợp đồng lao động.

**mul-02**: Có những hình thức xử lý kỷ luật lao động nào?

> Theo các khoản quy định trong Bộ luật Lao động, hiện có các hình thức kỷ luật sau:
> - Sa thải (kỷ luật sa thải) được áp dụng khi người lao động có các hành vi như trộm cắp, tham ô, đánh bạc, cố ý gây thương tích, sử dụng ma túy tại nơi làm việc; hoặc có hành vi tiết lộ bí mật kinh doanh, gây thiệt hại nghiêm trọng, quấy rối tình dục, v.v. (Khoản 1 và 2 Điều 125). 
> - Phạt tiền và cắt lương có thể được áp dụng thay cho việc thực hiện các hình thức kỷ luật khác (Khoản 2 Điều 127).

Extra claims: [{"claim": "Phạt tiền và cắt lương có thể được áp dụng thay cho việc thực hiện các hình thức kỷ luật khác (Khoản 2 Điều 127)", "kind": "wrong"}]

Judge: Câu trả lời chỉ nêu được 1/4 hình thức kỷ luật bắt buộc (sa thải), hoàn toàn bỏ manquer khiển trách, kéo dài thời hạn nâng lương và cách chức. Nghiêm trọng hơn, câu trả lời đưa "phạt tiền và cắt lương" – vốn là hành vi bị nghiêm cấm theo Điều 127 – thành một hình thức kỷ luật hợp pháp, gây hiểu nhầm nghiêm trọng cho người hỏi. Không có bài nào về cách chức hay kéo dài thời hạn nâng lương.
