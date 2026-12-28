# The same question, asked again

Written by `python scripts/answer_variability.py` from the versions of `docs/screenshots/live-timings.json` in git. Live answers of the frozen configuration, not of the test split. A few questions show that answers change, not how often or how much.

| question | live runs | different answers | different sets of cited clauses |
|---|---|---|---|
| Công ty có được trừ lương khi nhân viên làm hỏng thiết bị không? | 3 | 3 | 1 |
| Công ty trả lương chậm thì phải trả thêm gì cho người lao động? | 3 | 3 | 1 |
| Hợp đồng lao động bằng lời nói có giá trị không? | 3 | 3 | 2 |

## Công ty có được trừ lương khi nhân viên làm hỏng thiết bị không?

- 2026-12-27T23:21Z, commit `6f27ed5`, cites Khoản 1 Điều 102, Khoản 1 Điều 129, Khoản 3 Điều 102

  > Có. Theo Khoản 1 Điều 102, người sử dụng lao động chỉ được khấu trừ tiền lương để bồi thường thiệt hại do người lao động làm hư hỏng dụng cụ, thiết bị. Điều 129, Khoản 1 quy định người lao động phải bồi thường thiệt hại và có thể bị khấu trừ vào lương, trong trường hợp thiệt hại không nghiêm trọng thì tổng mức bồi thường không vượt quá 3 tháng tiền lương và sẽ được khấu trừ hằng tháng. Ngoài ra, theo Khoản 3 Điều 102, mức khấu trừ mỗi tháng không được vượt quá 30% tiền lương thực trả sau khi đã trừ các khoản bảo hiểm và thuế.

- 2026-12-28T12:59Z, commit `be65ebb`, cites Khoản 1 Điều 102, Khoản 3 Điều 102, Khoản 1 Điều 129

  > Có. Theo Khoản 1 Điều 102, người sử dụng lao động chỉ được khấu trừ tiền lương của người lao động để bồi thường thiệt hại do làm hư hỏng dụng cụ, thiết bị, tài sản của người sử dụng lao động. Khoản 3 Điều 102 quy định mức khấu trừ không được vượt quá 30 % tiền lương thực trả sau khi đã trừ các khoản bảo hiểm và thuế. Nếu thiệt hại không nghiêm trọng, theo Khoản 1 Điều 129, người lao động phải bồi thường không quá 03 tháng tiền lương và sẽ bị khấu trừ hàng tháng theo quy định tại khoản 3 Điều 102.

- 2026-12-28T13:20Z, commit `ca2f1e4`, cites Khoản 1 Điều 102, Khoản 3 Điều 102, Khoản 1 Điều 129

  > Có. Theo Khoản 1 Điều 102, người sử dụng lao động được khấu trừ tiền lương của người lao động để bồi thường thiệt hại do làm hư hỏng dụng cụ, thiết bị, tài sản của mình. Mức khấu trừ không được vượt quá 30 % tiền lương thực trả hằng tháng (Khoản 3 Điều 102). Điều 129 Khoản 1 cũng quy định người lao động phải bồi thường và có thể bị khấu trừ hàng tháng vào lương theo quy định trên.

## Công ty trả lương chậm thì phải trả thêm gì cho người lao động?

- 2026-12-27T23:21Z, commit `6f27ed5`, cites Khoản 4 Điều 97

  > Theo Khoản 4 Điều 97, nếu người sử dụng lao động trả lương chậm từ 15 ngày trở lên, họ phải đền bù cho người lao động một khoản tiền ít nhất bằng số tiền lãi của số tiền trả chậm, tính theo lãi suất huy động tiền gửi có kỳ hạn 01 tháng do ngân hàng nơi người sử dụng lao động mở tài khoản trả lương công bố tại thời điểm trả lương.

- 2026-12-28T12:59Z, commit `be65ebb`, cites Khoản 4 Điều 97

  > Nếu công ty trả lương chậm từ 15 ngày trở lên, theo Khoản 4 Điều 97, người sử dụng lao động phải đền bù cho người lao động một khoản tiền ít nhất bằng số tiền lãi của số tiền trả chậm tính theo lãi suất huy động tiền gửi có kỳ hạn 01 tháng do ngân hàng nơi công ty mở tài khoản trả lương công bố tại thời điểm trả lương.

- 2026-12-28T13:20Z, commit `ca2f1e4`, cites Khoản 4 Điều 97

  > Nếu công ty trả lương chậm (trừ 15 ngày trở lên), công ty phải bù đắp cho người lao động một khoản tiền ít nhất bằng số tiền lãi của số tiền trả chậm, tính theo lãi suất huy động tiền gửi có kỳ hạn 01 tháng do ngân hàng nơi công ty mở tài khoản trả lương công bố tại thời điểm trả lương.

## Hợp đồng lao động bằng lời nói có giá trị không?

- 2026-12-27T23:21Z, commit `6f27ed5`, cites Khoản 1 Điều 14, Khoản 2 Điều 14

  > Theo Khoản 2 Điều 14, hai bên có thể giao kết hợp đồng lao động bằng lời nói đối với hợp đồng có thời hạn dưới 01 tháng, trừ các trường hợp được quy định tại khoản 2 Điều 18, điểm a khoản 1 Điều 145 và khoản 1 Điều 162. Vì vậy, hợp đồng lao động bằng lời nói có giá trị khi thời hạn dưới một tháng và không thuộc các ngoại lệ nêu trên; trong các trường hợp khác, hợp đồng phải được giao kết bằng văn bản (Khoản 1 Điều 14).

- 2026-12-28T12:59Z, commit `be65ebb`, cites Khoản 2 Điều 14, Khoản 1 Điều 14

  > Theo Khoản 2 Điều 14, hai bên có thể giao kết hợp đồng lao động bằng lời nói đối với hợp đồng có thời hạn dưới 01 tháng, trừ các trường hợp quy định tại các khoản khác; do đó, hợp đồng bằng lời nói có giá trị trong trường hợp này. Ngoài ra, theo Khoản 1 Điều 14, hợp đồng lao động phải được giao kết bằng văn bản và làm thành 02 bản, trừ trường hợp được quy định tại Khoản 2 Điều 14.

- 2026-12-28T13:20Z, commit `ca2f1e4`, cites Khoản 2 Điều 14

  > Có. Theo Khoản 2 Điều 14, hai bên có thể giao kết hợp đồng lao động bằng lời nói đối với hợp đồng có thời hạn dưới 01 tháng, trừ những trường hợp được quy định tại các khoản, điểm khác.
