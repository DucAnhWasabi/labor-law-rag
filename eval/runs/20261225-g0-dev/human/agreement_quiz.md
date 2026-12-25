> **INVALID** (2026-12-25T21:11:50+07:00): 82/82 choices were option 1, all made between 19:23:36 and 19:27:00 (about 3.5 minutes, about 2.5 s per choice); the grades do not reflect a reading of the answers. Do not use these numbers.

# Human vs judge agreement: 20261225-g0-dev (all, 17 answers)

Produced by `python -m app.evaluation.human agreement --run-id 20261225-g0-dev --source quiz` from `human/quiz_grades.json` (blind human grades) and `results.jsonl`.

Graded 17 of 17 sampled answers.

| criterion | agree | % | Cohen's kappa | weighted kappa | left out (unsure) |
|---|---|---|---|---|---|
| correctness | 9/17 | 53% | 0.00 | 0.00 | 0 |
| faithful | 16/17 | 94% | 0.00 | n/a | 0 |
| references_match | 12/17 | 71% | 0.00 | n/a | 0 |

## correctness (rows: human, columns: judge)

| human \ judge | incorrect | partial | correct |
|---|---|---|---|
| incorrect | 0 | 0 | 0 |
| partial | 0 | 0 | 0 |
| correct | 1 | 7 | 9 |

## faithful (rows: human, columns: judge)

| human \ judge | False | True |
|---|---|---|
| False | 0 | 0 |
| True | 1 | 16 |

## references_match (rows: human, columns: judge)

| human \ judge | yes | no | none |
|---|---|---|---|
| yes | 12 | 0 | 5 |
| no | 0 | 0 | 0 |
| none | 0 | 0 | 0 |

## Disagreements

- **dir-01**: correctness: human=correct judge=partial
  - question: Sinh con thứ hai được nghỉ thai sản mấy tháng?
  - points, human: ['covered', 'covered']; judge: ['covered', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng 07 tháng nghỉ thai sản khi sinh con thứ hai và dẫn chiếu khoản 1 Điều 139 chính xác, nhưng bỏ sót ý bắt buộc thứ hai: thời gian nghỉ trước khi sinh không quá 02 tháng.
- **dir-04**: references_match: human=yes judge=none
  - question: Tiền lương thử việc ít nhất phải bằng bao nhiêu phần trăm mức lương của công việc đó?
  - points, human: ['covered']; judge: ['covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng mức tối thiểu 85% mức lương của công việc, khớp với Điều 26 đã trích dẫn. Không có thông tin thêm sai hay thiếu căn cứ. Không viết số Điều/Khoản nào trong lời văn.
- **dir-09**: correctness: human=correct judge=partial
  - question: Thời giờ làm việc của người chưa đủ 15 tuổi tối đa là bao nhiêu giờ trong một ngày?
  - points, human: ['covered', 'covered', 'covered']; judge: ['covered', 'missing', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời chỉ nêu được 1/3 ý bắt buộc (04 giờ/ngày). Thiếu hoàn toàn giới hạn 20 giờ/tuần và nghĩa vụ không được làm thêm giờ, không được làm việc ban đêm. Không có thông tin sai phạm hay viện dẫn không có căn cứ.
- **dir-12**: references_match: human=yes judge=none
  - question: Thời hạn tạm đình chỉ công việc của người lao động tối đa là bao lâu?
  - points, human: ['covered', 'covered']; judge: ['covered', 'covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng cả hai mốc thời gian (15 ngày và 90 ngày trong trường hợp đặc biệt) khớp với khoản 2 Điều 128 đã trích dẫn. Không có thông tin sai hay yếu tố nào ngoài ý bắt buộc. Lời văn không viện dẫn số Điều/Khoản nào.
- **dir-17**: references_match: human=yes judge=none
  - question: Tuổi nghỉ hưu của lao động nữ trong điều kiện lao động bình thường được điều chỉnh theo lộ trình đến bao nhiêu tuổi?
  - points, human: ['covered', 'covered']; judge: ['covered', 'covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đủ hai ý bắt buộc: đủ 60 tuổi và vào năm 2035, khớp với khoản 2 Điều 169 đã trích dẫn. Không có thông tin thêm sai hay không có căn cứ.
- **dir-26**: references_match: human=yes judge=none
  - question: Người sử dụng lao động tuyển người vào học nghề, tập nghề để làm việc cho mình có được thu học phí không?
  - points, human: ['covered']; judge: ['covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng ý bắt buộc: người sử dụng lao động không được thu học phí khi tuyển người vào học nghề, tập nghề. Nội dung khớp với khoản 3 Điều 61 đã được trích dẫn. Không có thông tin thêm sai hay không có căn cứ, không ghi số Điều/Khoản nào trong lời văn.
- **mul-01**: correctness: human=correct judge=partial
  - question: Thử việc tối đa bao lâu?
  - points, human: ['covered', 'covered', 'covered', 'covered', 'covered', 'covered']; judge: ['covered', 'covered', 'covered', 'covered', 'missing', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng 4 mức thời gian thử việc (180 ngày, 60 ngày, 30 ngày, 06 ngày) nhưng thiếu 2 ý bắt buộc quan trọng: (5) chỉ được thử việc một lần đối với một công việc và (6) thời gian thử việc do hai bên thỏa thuận. Về trích dẫn, câu trả lời chỉ ghi "Theo khoản 1 Điều 25" cho 180 ngày (đúng), nhưng không gắn số khoản cụ thể cho 3 mức còn lại (60, 30, 06 ngày) dù cả 4 khoản đều đã được trích dẫn đầy đủ. Nội dung nhắc đến Khoản 1 Điều 25 khớp với nguyên văn, không có thông tin sai lệch ngoài các ý bắt buộc.
- **mul-02**: correctness: human=correct judge=incorrect, faithful: human=True judge=False
  - question: Có những hình thức xử lý kỷ luật lao động nào?
  - points, human: ['covered', 'covered', 'covered', 'covered']; judge: ['missing', 'missing', 'missing', 'covered']
  - extra, human: no (-)
  - judge extra claim (wrong): quy định một hình thức kỷ luật là sa thải
  - judge extra claim (unsupported): việc phạt tiền, cắt lương không được coi là hình thức xử lý kỷ luật hợp pháp
  - judge: Câu hỏi yêu cầu liệt kê 4 hình thức xử lý kỷ luật lao động (Điều 124: khiển trách, kéo dài thời hạn nâng lương không quá 06 tháng, cách chức, sa thải). Hệ thống chỉ nêu được 1/4 hình thức (sa thải) và còn khẳng định sai rằng đó là 
- **mul-04**: correctness: human=correct judge=partial
  - question: Công ty đơn phương cho tôi nghỉ việc trái luật, tôi không muốn quay lại làm nữa thì công ty phải trả cho tôi những khoản gì?
  - points, human: ['covered', 'covered', 'covered', 'covered']; judge: ['covered', 'covered', 'missing', 'covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng 3/4 ý bắt buộc (tiền lương & bảo hiểm các loại cho ngày không làm việc, ít nhất 02 tháng lương, trợ cấp thôi việc theo Điều 46) và không có thông tin sai lệch hay bổ sung ngoài phạm vi. Tuy nhiên, câu trả lời bỏ sót ý 3: khoản tiền tương ứng với tiền lương trong những ngày không báo trước khi vi phạm thời hạn báo trước (có trong cùng Khoản 1 Điều 41 đã trích dẫn). Các điều/khoản được nhắc trong lời văn (Khoản 1 Điều 41, Khoản 2 Điều 41, Điều 46) đều được gán nội dung đúng.
- **mul-16**: correctness: human=correct judge=partial
  - question: Nghỉ thai sản xong quay lại làm thì tôi có được giữ việc cũ không, và nếu muốn nghỉ thêm thì có được không?
  - points, human: ['covered', 'covered', 'covered', 'covered']; judge: ['covered', 'missing', 'missing', 'covered']
  - extra, human: no (-)
  - judge: Câu trả lời đã nêu đúng việc được bảo đảm việc làm cũ (ý 1) và được nghỉ thêm không hưởng lương sau khi thỏa thuận với người sử dụng lao động (ý 4). Tuy nhiên, câu trả lời bỏ sót hai ý quan trọng: (i) không bị cắt giảm tiền lương và quyền, lợi ích so với trước khi nghỉ thai sản; (ii) nếu việc làm cũ không còn thì phải được bố trí việc khác với mức lương không thấp hơn. Các điều khoản được trích dẫn trong lời văn đều khớp nội dung, không có thông tin sai hay không có căn cứ.
- **par-10**: correctness: human=correct judge=partial
  - question: Ông nội tôi mất thì tôi được nghỉ mấy ngày, có được trả lương không?
  - points, human: ['covered', 'covered', 'covered']; judge: ['covered', 'covered', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng số ngày nghỉ (01 ngày) và tính chất không hưởng lương, dẫn chiếu đúng Khoản 2 Điều 115. Tuy nhiên, thiếu ý bắt buộc về việc phải thông báo cho người sử dụng lao động.
- **par-12**: correctness: human=correct judge=partial
  - question: Tôi lỡ tay làm hỏng máy của công ty, thiệt hại không lớn, thì phải đền tối đa bao nhiêu?
  - points, human: ['covered', 'covered', 'covered']; judge: ['covered', 'missing', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng mức tối đa 03 tháng tiền lương và trích dẫn đúng Khoản 1 Điều 129. Tuy nhiên, câu trả lời bỏ sót điều kiện quan trọng về giá trị thiệt hại không quá 10 tháng lương tối thiểu vùng, đồng thời không đề cập đến việc tiền bồi thường bị khấu trừ hằng tháng vào lương theo khoản 3 Điều 102.
- **par-21**: references_match: human=yes judge=none
  - question: Chỗ làm có nguy cơ sập, đe dọa tính mạng thì tôi có quyền không làm không?
  - points, human: ['covered']; judge: ['covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng ý bắt buộc: người lao động có quyền từ chối làm việc khi có nguy cơ rõ ràng đe dọa trực tiếp đến tính mạng, sức khỏe, khớp hoàn toàn với điểm d khoản 1 Điều 5 đã trích dẫn. Không có khẳng định thừa hay sai, không có trích dẫn điều/khoản trong lời văn.

# Human vs judge agreement: 20261225-g0-dev (graded before, 10 answers)

Produced by `python -m app.evaluation.human agreement --run-id 20261225-g0-dev --source quiz` from `human/quiz_grades.json` (blind human grades) and `results.jsonl`.

Graded 10 of 10 sampled answers.

| criterion | agree | % | Cohen's kappa | weighted kappa | left out (unsure) |
|---|---|---|---|---|---|
| correctness | 5/10 | 50% | 0.00 | 0.00 | 0 |
| faithful | 9/10 | 90% | 0.00 | n/a | 0 |
| references_match | 8/10 | 80% | 0.00 | n/a | 0 |

## correctness (rows: human, columns: judge)

| human \ judge | incorrect | partial | correct |
|---|---|---|---|
| incorrect | 0 | 0 | 0 |
| partial | 0 | 0 | 0 |
| correct | 1 | 4 | 5 |

## faithful (rows: human, columns: judge)

| human \ judge | False | True |
|---|---|---|
| False | 0 | 0 |
| True | 1 | 9 |

## references_match (rows: human, columns: judge)

| human \ judge | yes | no | none |
|---|---|---|---|
| yes | 8 | 0 | 2 |
| no | 0 | 0 | 0 |
| none | 0 | 0 | 0 |

## Disagreements

- **dir-04**: references_match: human=yes judge=none
  - question: Tiền lương thử việc ít nhất phải bằng bao nhiêu phần trăm mức lương của công việc đó?
  - points, human: ['covered']; judge: ['covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng mức tối thiểu 85% mức lương của công việc, khớp với Điều 26 đã trích dẫn. Không có thông tin thêm sai hay thiếu căn cứ. Không viết số Điều/Khoản nào trong lời văn.
- **dir-09**: correctness: human=correct judge=partial
  - question: Thời giờ làm việc của người chưa đủ 15 tuổi tối đa là bao nhiêu giờ trong một ngày?
  - points, human: ['covered', 'covered', 'covered']; judge: ['covered', 'missing', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời chỉ nêu được 1/3 ý bắt buộc (04 giờ/ngày). Thiếu hoàn toàn giới hạn 20 giờ/tuần và nghĩa vụ không được làm thêm giờ, không được làm việc ban đêm. Không có thông tin sai phạm hay viện dẫn không có căn cứ.
- **dir-12**: references_match: human=yes judge=none
  - question: Thời hạn tạm đình chỉ công việc của người lao động tối đa là bao lâu?
  - points, human: ['covered', 'covered']; judge: ['covered', 'covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng cả hai mốc thời gian (15 ngày và 90 ngày trong trường hợp đặc biệt) khớp với khoản 2 Điều 128 đã trích dẫn. Không có thông tin sai hay yếu tố nào ngoài ý bắt buộc. Lời văn không viện dẫn số Điều/Khoản nào.
- **mul-01**: correctness: human=correct judge=partial
  - question: Thử việc tối đa bao lâu?
  - points, human: ['covered', 'covered', 'covered', 'covered', 'covered', 'covered']; judge: ['covered', 'covered', 'covered', 'covered', 'missing', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng 4 mức thời gian thử việc (180 ngày, 60 ngày, 30 ngày, 06 ngày) nhưng thiếu 2 ý bắt buộc quan trọng: (5) chỉ được thử việc một lần đối với một công việc và (6) thời gian thử việc do hai bên thỏa thuận. Về trích dẫn, câu trả lời chỉ ghi "Theo khoản 1 Điều 25" cho 180 ngày (đúng), nhưng không gắn số khoản cụ thể cho 3 mức còn lại (60, 30, 06 ngày) dù cả 4 khoản đều đã được trích dẫn đầy đủ. Nội dung nhắc đến Khoản 1 Điều 25 khớp với nguyên văn, không có thông tin sai lệch ngoài các ý bắt buộc.
- **mul-02**: correctness: human=correct judge=incorrect, faithful: human=True judge=False
  - question: Có những hình thức xử lý kỷ luật lao động nào?
  - points, human: ['covered', 'covered', 'covered', 'covered']; judge: ['missing', 'missing', 'missing', 'covered']
  - extra, human: no (-)
  - judge extra claim (wrong): quy định một hình thức kỷ luật là sa thải
  - judge extra claim (unsupported): việc phạt tiền, cắt lương không được coi là hình thức xử lý kỷ luật hợp pháp
  - judge: Câu hỏi yêu cầu liệt kê 4 hình thức xử lý kỷ luật lao động (Điều 124: khiển trách, kéo dài thời hạn nâng lương không quá 06 tháng, cách chức, sa thải). Hệ thống chỉ nêu được 1/4 hình thức (sa thải) và còn khẳng định sai rằng đó là 
- **par-10**: correctness: human=correct judge=partial
  - question: Ông nội tôi mất thì tôi được nghỉ mấy ngày, có được trả lương không?
  - points, human: ['covered', 'covered', 'covered']; judge: ['covered', 'covered', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng số ngày nghỉ (01 ngày) và tính chất không hưởng lương, dẫn chiếu đúng Khoản 2 Điều 115. Tuy nhiên, thiếu ý bắt buộc về việc phải thông báo cho người sử dụng lao động.
- **par-12**: correctness: human=correct judge=partial
  - question: Tôi lỡ tay làm hỏng máy của công ty, thiệt hại không lớn, thì phải đền tối đa bao nhiêu?
  - points, human: ['covered', 'covered', 'covered']; judge: ['covered', 'missing', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng mức tối đa 03 tháng tiền lương và trích dẫn đúng Khoản 1 Điều 129. Tuy nhiên, câu trả lời bỏ sót điều kiện quan trọng về giá trị thiệt hại không quá 10 tháng lương tối thiểu vùng, đồng thời không đề cập đến việc tiền bồi thường bị khấu trừ hằng tháng vào lương theo khoản 3 Điều 102.

# Human vs judge agreement: 20261225-g0-dev (never graded, 7 answers)

Produced by `python -m app.evaluation.human agreement --run-id 20261225-g0-dev --source quiz` from `human/quiz_grades.json` (blind human grades) and `results.jsonl`.

Graded 7 of 7 sampled answers.

| criterion | agree | % | Cohen's kappa | weighted kappa | left out (unsure) |
|---|---|---|---|---|---|
| correctness | 4/7 | 57% | 0.00 | 0.00 | 0 |
| faithful | 7/7 | 100% | n/a | n/a | 0 |
| references_match | 4/7 | 57% | 0.00 | n/a | 0 |

## correctness (rows: human, columns: judge)

| human \ judge | incorrect | partial | correct |
|---|---|---|---|
| incorrect | 0 | 0 | 0 |
| partial | 0 | 0 | 0 |
| correct | 0 | 3 | 4 |

## faithful (rows: human, columns: judge)

| human \ judge | False | True |
|---|---|---|
| False | 0 | 0 |
| True | 0 | 7 |

## references_match (rows: human, columns: judge)

| human \ judge | yes | no | none |
|---|---|---|---|
| yes | 4 | 0 | 3 |
| no | 0 | 0 | 0 |
| none | 0 | 0 | 0 |

## Disagreements

- **dir-01**: correctness: human=correct judge=partial
  - question: Sinh con thứ hai được nghỉ thai sản mấy tháng?
  - points, human: ['covered', 'covered']; judge: ['covered', 'missing']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng 07 tháng nghỉ thai sản khi sinh con thứ hai và dẫn chiếu khoản 1 Điều 139 chính xác, nhưng bỏ sót ý bắt buộc thứ hai: thời gian nghỉ trước khi sinh không quá 02 tháng.
- **dir-17**: references_match: human=yes judge=none
  - question: Tuổi nghỉ hưu của lao động nữ trong điều kiện lao động bình thường được điều chỉnh theo lộ trình đến bao nhiêu tuổi?
  - points, human: ['covered', 'covered']; judge: ['covered', 'covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đủ hai ý bắt buộc: đủ 60 tuổi và vào năm 2035, khớp với khoản 2 Điều 169 đã trích dẫn. Không có thông tin thêm sai hay không có căn cứ.
- **dir-26**: references_match: human=yes judge=none
  - question: Người sử dụng lao động tuyển người vào học nghề, tập nghề để làm việc cho mình có được thu học phí không?
  - points, human: ['covered']; judge: ['covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng ý bắt buộc: người sử dụng lao động không được thu học phí khi tuyển người vào học nghề, tập nghề. Nội dung khớp với khoản 3 Điều 61 đã được trích dẫn. Không có thông tin thêm sai hay không có căn cứ, không ghi số Điều/Khoản nào trong lời văn.
- **mul-04**: correctness: human=correct judge=partial
  - question: Công ty đơn phương cho tôi nghỉ việc trái luật, tôi không muốn quay lại làm nữa thì công ty phải trả cho tôi những khoản gì?
  - points, human: ['covered', 'covered', 'covered', 'covered']; judge: ['covered', 'covered', 'missing', 'covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng 3/4 ý bắt buộc (tiền lương & bảo hiểm các loại cho ngày không làm việc, ít nhất 02 tháng lương, trợ cấp thôi việc theo Điều 46) và không có thông tin sai lệch hay bổ sung ngoài phạm vi. Tuy nhiên, câu trả lời bỏ sót ý 3: khoản tiền tương ứng với tiền lương trong những ngày không báo trước khi vi phạm thời hạn báo trước (có trong cùng Khoản 1 Điều 41 đã trích dẫn). Các điều/khoản được nhắc trong lời văn (Khoản 1 Điều 41, Khoản 2 Điều 41, Điều 46) đều được gán nội dung đúng.
- **mul-16**: correctness: human=correct judge=partial
  - question: Nghỉ thai sản xong quay lại làm thì tôi có được giữ việc cũ không, và nếu muốn nghỉ thêm thì có được không?
  - points, human: ['covered', 'covered', 'covered', 'covered']; judge: ['covered', 'missing', 'missing', 'covered']
  - extra, human: no (-)
  - judge: Câu trả lời đã nêu đúng việc được bảo đảm việc làm cũ (ý 1) và được nghỉ thêm không hưởng lương sau khi thỏa thuận với người sử dụng lao động (ý 4). Tuy nhiên, câu trả lời bỏ sót hai ý quan trọng: (i) không bị cắt giảm tiền lương và quyền, lợi ích so với trước khi nghỉ thai sản; (ii) nếu việc làm cũ không còn thì phải được bố trí việc khác với mức lương không thấp hơn. Các điều khoản được trích dẫn trong lời văn đều khớp nội dung, không có thông tin sai hay không có căn cứ.
- **par-21**: references_match: human=yes judge=none
  - question: Chỗ làm có nguy cơ sập, đe dọa tính mạng thì tôi có quyền không làm không?
  - points, human: ['covered']; judge: ['covered']
  - extra, human: no (-)
  - judge: Câu trả lời nêu đúng ý bắt buộc: người lao động có quyền từ chối làm việc khi có nguy cơ rõ ràng đe dọa trực tiếp đến tính mạng, sức khỏe, khớp hoàn toàn với điểm d khoản 1 Điều 5 đã trích dẫn. Không có khẳng định thừa hay sai, không có trích dẫn điều/khoản trong lời văn.
