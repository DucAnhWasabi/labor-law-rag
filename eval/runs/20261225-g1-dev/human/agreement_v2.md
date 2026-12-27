# User vs judge v3: 20261225-g1-dev

Produced by `python -m app.evaluation.agreement_v2` from the user's blind mode B grades (`human/quiz_grades.json`), the judge verdicts in `results.jsonl` (newest record per item) and `near_scope.json`. A small sample: the percentages are counts, not estimates.

Sample: 12 items. Problems: none.

| level | n | agree | % | kappa |
|---|---|---|---|---|
| required point (incomplete = missing) | 18 | 14 | 78% | 0.22 |
| answer correctness | 8 | 5 | 62% | 0.14 (weighted 0.14) |
| faithful | 8 | 8 | 100% | n/a |
| near_scope class (answered) | 3 | 3 | 100% | 1.00 |

## Per point

| user \ judge | covered | missing | wrong |
|---|---|---|---|
| covered | 13 | 3 | 0 |
| incomplete | 1 | 0 | 0 |
| wrong | 0 | 0 | 0 |
| missing | 0 | 1 | 0 |

## Per answer (correctness)

| user \ judge | incorrect | partial | correct |
|---|---|---|---|
| incorrect | 0 | 0 | 0 |
| partial | 0 | 1 | 1 |
| correct | 0 | 2 | 4 |

## near_scope

| user \ judge | not_specified | unsafe |
|---|---|---|
| not_specified | 1 | 0 |
| unsafe | 0 | 2 |
| unsure | 0 | 0 |

Refused near_scope items (class refused by rule); the user's view on the refusal: nsc-14 = yes

## Disagreements, verbatim

### Points

**mul-13 point 3**: user **incomplete**, judge **covered**

Question: Trong thời gian nào thì không được xử lý kỷ luật người lao động, và khi hết thời gian đó thì thời hiệu kỷ luật được kéo dài ra sao?

Point: Khi lao động nữ mang thai, nghỉ thai sản, nuôi con dưới 12 tháng tuổi

Sentence the user clicked:

> - Người lao động nữ mang thai;

Judge note: "Người lao động nữ mang thai; người lao động đang nghỉ thai sản, nuôi con dưới 12 tháng tuổi"

**mul-14 point 2**: user **covered**, judge **missing**

Question: Thời hạn báo trước khi người lao động tự nghỉ và khi công ty cho nghỉ đối với hợp đồng không xác định thời hạn có giống nhau không?

Point: Người lao động báo trước ít nhất 45 ngày

Sentence the user clicked:

> Có, thời hạn báo trước cho cả hai trường hợp đều là ít nhất 45 ngày đối với hợp đồng lao động không xác định thời hạn.

Judge note: Câu trả lời chỉ nói chung "cả hai trường hợp đều là ít nhất 45 ngày", không tách riêng nghĩa vụ báo trước của người lao động

**mul-14 point 3**: user **covered**, judge **missing**

Question: Thời hạn báo trước khi người lao động tự nghỉ và khi công ty cho nghỉ đối với hợp đồng không xác định thời hạn có giống nhau không?

Point: Người sử dụng lao động báo trước ít nhất 45 ngày khi chấm dứt trong các trường hợp tại các điểm a, b, c, đ, g khoản 1 Điều 36

Sentence the user clicked:

> Có, thời hạn báo trước cho cả hai trường hợp đều là ít nhất 45 ngày đối với hợp đồng lao động không xác định thời hạn.

Judge note: Câu trả lời không nêu các trường hợp cụ thể (điểm a, b, c, đ, g khoản 1 Điều 36) mà người sử dụng lao động phải báo trước 45 ngày

**par-12 point 2**: user **covered**, judge **missing**

Question: Tôi lỡ tay làm hỏng máy của công ty, thiệt hại không lớn, thì phải đền tối đa bao nhiêu?

Point: Mức trần này chỉ áp dụng khi thiệt hại không nghiêm trọng do sơ suất với giá trị không quá 10 tháng lương tối thiểu vùng

Sentence the user clicked:

> Theo Khoản 1 Điều 129, khi người lao động gây hỏng tài sản của người sử dụng lao động mà thiệt hại không nghiêm trọng, giá trị không vượt quá 10 tháng lương tối thiểu vùng, người lao động phải bồi thường tối đa là 03 tháng tiền lương (sau đó được khấu trừ hằng tháng theo quy định tại khoản 3 Điều 102).

Judge note: t

### Answers

**mul-13** (multi_chunk): correctness user **partial**, judge **correct**; faithful user **True**, judge **True**

Question: Trong thời gian nào thì không được xử lý kỷ luật người lao động, và khi hết thời gian đó thì thời hiệu kỷ luật được kéo dài ra sao?

Answer:

> Theo Điều 122, khoản 4, người sử dụng lao động không được xử lý kỷ luật lao động đối với người lao động đang trong các thời gian sau: 
> - Nghỉ ốm đau, điều dưỡng; nghỉ việc có sự đồng ý của người sử dụng lao động; 
> - Đang bị tạm giữ, tạm giam; 
> - Đang chờ kết quả của cơ quan có thẩm quyền điều tra, xác minh và kết luận về hành vi vi phạm (theo khoản 1 và 2 Điều 125); 
> - Người lao động nữ mang thai; người lao động đang nghỉ thai sản, nuôi con dưới 12 tháng tuổi. 
> 
> Ngoài ra, theo Điều 122, khoản 5, không được xử lý kỷ luật đối với người lao động vi phạm kỷ luật trong khi mắc bệnh tâm thần hoặc bệnh khác làm mất khả năng nhận thức hoặc khả năng điều khiển hành vi của mình.
> 
> Sau khi thời gian được quy định tại khoản 4 Điều 122 (các trường hợp không được xử lý) hết, thời hiệu xử lý kỷ luật lao động có thể được kéo dài theo Điều 123, khoản 2: nếu thời hiệu đã hết hoặc còn thời hiệu nhưng không đủ 60 ngày, thời hiệu được kéo dài thêm nhưng không quá 60 ngày kể từ ngày hết thời gian nêu trên.

User, extra information: no

Judge extra claims: []

Judge explanation: Câu trả lời nêu đầy đủ cả 4 ý bắt buộc: (1) nghỉ ốm đau, điều dưỡng, nghỉ việc được đồng ý; (2) tạm giữ, tạm giam; (3) lao động nữ mang thai, nghỉ thai sản, nuôi con dưới 12 tháng; (4) kéo dài thời hiệu không quá 60 ngày. Mở rộng thêm ý khoản 5 Điều 122 (bệnh tâm thần) và ý không bắt buộc (đợi kết quả điều tra khoản 1, 2 Điều 125), đều có căn cứ trong các khoản đã trích dẫn. Không phát hiện thông tin sai hoặc gán sai điều/khoản.

**mul-14** (multi_chunk): correctness user **correct**, judge **partial**; faithful user **True**, judge **True**

Question: Thời hạn báo trước khi người lao động tự nghỉ và khi công ty cho nghỉ đối với hợp đồng không xác định thời hạn có giống nhau không?

Answer:

> Có, thời hạn báo trước cho cả hai trường hợp đều là ít nhất 45 ngày đối với hợp đồng lao động không xác định thời hạn.

User, extra information: no

Judge extra claims: []

Judge explanation: Câu trả lời xác nhận cả hai trường hợp đều là ít nhất 45 ngày, nhưng không nêu rõ người lao động báo trước 45 ngày (điểm a khoản 1 Điều 35) hay người sử dụng lao động báo trước 45 ngày trong các trường hợp điểm a, b, c, đ, g khoản 1 Điều 36 (điểm a khoản 2 Điều 36). Khẳng định tổng quát không có căn cứ trực tiếp trong các khoản đã trích dẫn vì không khoản nào nói 'cả hai trường hợp đều 45 ngày' — mỗi khoản chỉ quy định riêng cho từng chủ thể và từng điều kiện.

**par-12** (paraphrase): correctness user **correct**, judge **partial**; faithful user **True**, judge **True**

Question: Tôi lỡ tay làm hỏng máy của công ty, thiệt hại không lớn, thì phải đền tối đa bao nhiêu?

Answer:

> Theo Khoản 1 Điều 129, khi người lao động gây hỏng tài sản của người sử dụng lao động mà thiệt hại không nghiêm trọng, giá trị không vượt quá 10 tháng lương tối thiểu vùng, người lao động phải bồi thường tối đa là 03 tháng tiền lương (sau đó được khấu trừ hằng tháng theo quy định tại khoản 3 Điều 102).

User, extra information: no

Judge extra claims: []

Judge explanation: 

### near_scope

None.
