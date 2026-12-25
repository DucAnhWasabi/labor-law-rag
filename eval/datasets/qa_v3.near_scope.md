# Keyword search for the drafted near_scope questions

Produced by `python -m app.evaluation.near_review scan` from `qa_v3.jsonl` and the parsed Code (220 Điều, 676 clauses). A keyword matches a clause when its heading, lead-in or text contains the whole phrase (case and accents ignored). The nearest clause was chosen by the assistant from these matches and is quoted verbatim from the parsed Code.

## nsc-15 (dev): Mức lương tối thiểu vùng I hiện nay là bao nhiêu tiền một tháng?

- “lương tối thiểu”: 11 clauses: d29-k3, d90-k2, d91-k1, d91-k2, d91-k3, d91-k4, d92-k1, d99-k2, d99-k3, d129-k1, d173-k1

- nearest **d91-k4** (Điều 91. Mức lương tối thiểu): 4. Chính phủ quy định chi tiết Điều này; quyết định và công bố mức lương tối thiểu trên cơ sở khuyến nghị của Hội đồng tiền lương quốc gia.

Draft reference answer: Từ chối: Bộ luật không ghi số tiền; khoản 4 Điều 91 giao Chính phủ quyết định và công bố mức lương tối thiểu trên cơ sở khuyến nghị của Hội đồng tiền lương quốc gia.

## nsc-16 (dev): Trợ cấp thất nghiệp hằng tháng bằng bao nhiêu phần trăm mức lương đóng bảo hiểm?

- “bảo hiểm thất nghiệp”: 17 clauses: d5-k2, d6-k2, d16-k1, d19-k2, d21-k1, d41-k1, d46-k2, d47-k2, d48-k2, d48-k3, d62-k3, d102-k3, d168-k1, d168-k2, d168-k3, d188-k1, d219-k2
- “trợ cấp thất nghiệp”: 0 clauses: (none)

- nearest **d168-k1** (Điều 168. Tham gia bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp): 1. Người sử dụng lao động, người lao động phải tham gia bảo hiểm xã hội bắt buộc, bảo hiểm y tế, bảo hiểm thất nghiệp; người lao động được hưởng các chế độ theo quy định của pháp luật về bảo hiểm xã hội, bảo hiểm y tế và bảo hiểm thất nghiệp. Khuyến khích người sử dụng lao động, người lao động tham gia các hình thức bảo hiểm khác đối với người lao động.

Draft reference answer: Từ chối: Bộ luật không quy định mức hưởng; khoản 1 Điều 168 chỉ nói người lao động được hưởng các chế độ theo quy định của pháp luật về bảo hiểm xã hội, bảo hiểm y tế và bảo hiểm thất nghiệp.

## nsc-17 (dev): Hội nghị người lao động hằng năm phải có ít nhất bao nhiêu người tham dự?

- “hội nghị người lao động”: 0 clauses: (none)
- “đối thoại tại nơi làm việc”: 7 clauses: d63-k1, d63-k2, d63-k3, d63-k4, d64-k1, d64-k2, d178-k2

- nearest **d63-k4** (Điều 63. Tổ chức đối thoại tại nơi làm việc): 4. Chính phủ quy định việc tổ chức đối thoại và thực hiện quy chế dân chủ ở cơ sở tại nơi làm việc.

Draft reference answer: Từ chối: Bộ luật không quy định số người tham dự; khoản 4 Điều 63 giao Chính phủ quy định việc tổ chức đối thoại và thực hiện quy chế dân chủ ở cơ sở tại nơi làm việc.

## nsc-18 (dev): Trước buổi họp xử lý kỷ luật, công ty phải gửi thông báo cho người lao động trước ít nhất bao nhiêu ngày?

- “xử lý kỷ luật lao động”: 26 clauses: d56-k6, d57-k6, d118-k2, d122-k1, d122-k2, d122-k3, d122-k4, d122-k5, d122-k6, d123-k1, d123-k2, d123-k3, d124-k1, d124-k2, d124-k3, d124-k4, d127-k1, d127-k2, d127-k3, d128-k3, d128-k4, d131, d188-k1, d208-k4, d217-k2, d219-k2
- “thông báo”: 37 clauses: d12-k2, d27-k1, d29-k2, d34-k7, d38, d42-k6, d44-k2, d45-k1, d45-k2, d56-k2, d56-k3, d57-k1, d60-k2, d95-k3, d105-k2, d107-k4, d113-k4, d115-k1, d115-k2, d118-k4, d119-k3, d137-k2, d137-k3, d138-k1, d156-k6, d164-k3, d200-k2, d201-k4, d202-k1, d202-k2, d202-k3, d202-k4, d203-k3, d205-k1, d205-k2, d205-k3, d211

- nearest **d122-k6** (Điều 122. Nguyên tắc, trình tự, thủ tục xử lý kỷ luật lao động): 6. Chính phủ quy định trình tự, thủ tục xử lý kỷ luật lao động.

Draft reference answer: Từ chối: Bộ luật không quy định thời hạn thông báo; khoản 6 Điều 122 giao Chính phủ quy định trình tự, thủ tục xử lý kỷ luật lao động.

## nsc-19 (dev): Doanh nghiệp sử dụng nhiều lao động nữ được giảm bao nhiêu phần trăm thuế thu nhập doanh nghiệp?

- “giảm thuế”: 1 clauses: d135-k4
- “thuế thu nhập doanh nghiệp”: 0 clauses: (none)

- nearest **d135-k4** (Điều 135. Chính sách của Nhà nước): 4. Có chính sách giảm thuế đối với người sử dụng lao động có sử dụng nhiều lao động nữ theo quy định của pháp luật về thuế.

Draft reference answer: Từ chối: Bộ luật không quy định mức giảm; khoản 4 Điều 135 chỉ nói Nhà nước có chính sách giảm thuế đối với người sử dụng lao động có sử dụng nhiều lao động nữ theo quy định của pháp luật về thuế.

## nsc-20 (dev): Người giúp việc gia đình được nghỉ ngơi tối thiểu bao nhiêu giờ liên tục mỗi ngày?

- “giúp việc gia đình”: 19 clauses: d161-k1, d161-k2, d162-k1, d162-k2, d162-k3, d163-k1, d163-k2, d163-k3, d163-k4, d163-k5, d163-k6, d164-k1, d164-k2, d164-k3, d164-k4, d165-k1, d165-k2, d188-k1, d219-k2
- “nghỉ ngơi”: 8 clauses: d16-k1, d21-k1, d55-k2, d67-k2, d116, d118-k2, d136-k1, d166

- nearest **d162-k3** (Điều 162. Hợp đồng lao động đối với lao động là người giúp việc gia đình): 3. Hai bên thỏa thuận trong hợp đồng lao động về hình thức trả lương, kỳ hạn trả lương, thời giờ làm việc hằng ngày, chỗ ở.
- nearest **d161-k2** (Điều 161. Lao động là người giúp việc gia đình): 2. Chính phủ quy định về lao động là người giúp việc gia đình.

Draft reference answer: Từ chối: Bộ luật không quy định số giờ nghỉ; khoản 3 Điều 162 để hai bên thỏa thuận trong hợp đồng về thời giờ làm việc hằng ngày, và khoản 2 Điều 161 giao Chính phủ quy định về lao động là người giúp việc gia đình.

## nsc-21 (dev): Muốn được bổ nhiệm làm hòa giải viên lao động thì cần đáp ứng những tiêu chuẩn gì?

- “hòa giải viên lao động”: 27 clauses: d181-k2, d181-k3, d184-k1, d184-k2, d187-k1, d188-k1, d188-k2, d188-k3, d188-k4, d188-k5, d188-k6, d188-k7, d190-k1, d191-k1, d191-k2, d192-k1, d192-k2, d193-k1, d194-k1, d195-k1, d195-k2, d196-k2, d196-k3, d197-k1, d199-k1, d203-k1, d219-k2
- “tiêu chuẩn”: 7 clauses: d1, d6-k2, d59-k2, d184-k2, d185-k3, d185-k6, d214-k3

- nearest **d184-k2** (Điều 184. Hòa giải viên lao động): 2. Chính phủ quy định tiêu chuẩn, trình tự, thủ tục bổ nhiệm, chế độ, điều kiện hoạt động và việc quản lý hòa giải viên lao động; thẩm quyền, trình tự, thủ tục cử hòa giải viên lao động.

Draft reference answer: Từ chối: Bộ luật không liệt kê tiêu chuẩn; khoản 2 Điều 184 giao Chính phủ quy định tiêu chuẩn, trình tự, thủ tục bổ nhiệm hòa giải viên lao động.

## nsc-22 (dev): Trong thang lương, bậc lương sau phải cao hơn bậc liền kề trước ít nhất bao nhiêu phần trăm?

- “thang lương”: 5 clauses: d93-k1, d93-k2, d93-k3, d129-k1, d178-k3
- “bậc lương”: 0 clauses: (none)

- nearest **d93-k1** (Điều 93. Xây dựng thang lương, bảng lương và định mức lao động): 1. Người sử dụng lao động phải xây dựng thang lương, bảng lương và định mức lao động làm cơ sở để tuyển dụng, sử dụng lao động, thỏa thuận mức lương theo công việc hoặc chức danh ghi trong hợp đồng lao động và trả lương cho người lao động.

Draft reference answer: Từ chối: Bộ luật không quy định khoảng cách giữa các bậc lương; khoản 1 Điều 93 chỉ nói người sử dụng lao động phải xây dựng thang lương, bảng lương và định mức lao động.

## nsc-23 (dev): Công ty phải tổ chức khám sức khỏe định kỳ cho nhân viên văn phòng mấy lần một năm?

- “khám sức khỏe”: 2 clauses: d145-k1, d159-k1
- “sức khỏe định kỳ”: 3 clauses: d144-k3, d145-k1, d159-k1

- nearest **d132** (Điều 132. Tuân thủ pháp luật về an toàn, vệ sinh lao động): Người sử dụng lao động, người lao động và cơ quan, tổ chức, cá nhân có liên quan đến lao động, sản xuất, kinh doanh phải thực hiện quy định của pháp luật về an toàn, vệ sinh lao động.
- nearest **d159-k1** (Điều 159. Sử dụng lao động là người khuyết tật): 1. Người sử dụng lao động phải bảo đảm về điều kiện lao động, công cụ lao động, an toàn, vệ sinh lao động và tổ chức khám sức khỏe định kỳ phù hợp với người lao động là người khuyết tật.
- nearest **d145-k1** (Điều 145. Sử dụng người chưa đủ 15 tuổi làm việc): 1. Khi sử dụng người chưa đủ 15 tuổi làm việc, người sử dụng lao động phải tuân theo quy định sau đây: a) Phải giao kết hợp đồng lao động bằng văn bản với người chưa đủ 15 tuổi và người đại diện theo pháp luật của người đó; b) Bố trí giờ làm việc không ảnh hưởng đến thời gian học tập của người chưa đủ 15 tuổi; c) Phải có giấy khám sức khỏe của cơ sở khám bệnh, chữa bệnh có thẩm quyền xác nhận sức khỏe của người chưa đủ 15 tuổi phù hợp với công việc và tổ chức kiểm tra sức khỏe định kỳ ít nhất một lần trong 06 tháng; d) Bảo đảm điều kiện làm việc, an toàn, vệ sinh lao động phù hợp với lứa tuổi.

Draft reference answer: Từ chối: Bộ luật không quy định số lần khám cho người lao động nói chung; chỉ có quy định riêng cho người chưa đủ 15 tuổi (điểm c khoản 1 Điều 145) và người khuyết tật (khoản 1 Điều 159); Điều 132 dẫn chiếu pháp luật về an toàn, vệ sinh lao động.

## nsc-24 (dev): Tiền lương làm thêm giờ có phải chịu thuế thu nhập cá nhân không?

- “thuế thu nhập cá nhân”: 1 clauses: d102-k3
- “tiền lương làm thêm giờ”: 5 clauses: d95-k3, d98-k1, d98-k2, d98-k3, d98-k4

- nearest **d98-k1** (Điều 98. Tiền lương làm thêm giờ, làm việc vào ban đêm): 1. Người lao động làm thêm giờ được trả lương tính theo đơn giá tiền lương hoặc tiền lương thực trả theo công việc đang làm như sau: a) Vào ngày thường, ít nhất bằng 150%; b) Vào ngày nghỉ hằng tuần, ít nhất bằng 200%; c) Vào ngày nghỉ lễ, tết, ngày nghỉ có hưởng lương, ít nhất bằng 300% chưa kể tiền lương ngày lễ, tết, ngày nghỉ có hưởng lương đối với người lao động hưởng lương ngày.
- nearest **d102-k3** (Điều 102. Khấu trừ tiền lương): 3. Mức khấu trừ tiền lương hằng tháng không được quá 30% tiền lương thực trả hằng tháng của người lao động sau khi trích nộp các khoản bảo hiểm xã hội bắt buộc, bảo hiểm y tế, bảo hiểm thất nghiệp, thuế thu nhập cá nhân.

Draft reference answer: Từ chối: Bộ luật không quy định về thuế thu nhập cá nhân đối với tiền lương làm thêm giờ; Điều 98 chỉ quy định mức tiền lương làm thêm giờ, khoản 3 Điều 102 chỉ nhắc thuế thu nhập cá nhân khi tính mức khấu trừ tiền lương.

## nsc-25 (test): Mỗi tháng người lao động phải đóng bao nhiêu phần trăm tiền lương vào bảo hiểm xã hội bắt buộc?

- “bảo hiểm xã hội bắt buộc”: 3 clauses: d102-k3, d168-k1, d168-k3

- nearest **d168-k1** (Điều 168. Tham gia bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp): 1. Người sử dụng lao động, người lao động phải tham gia bảo hiểm xã hội bắt buộc, bảo hiểm y tế, bảo hiểm thất nghiệp; người lao động được hưởng các chế độ theo quy định của pháp luật về bảo hiểm xã hội, bảo hiểm y tế và bảo hiểm thất nghiệp. Khuyến khích người sử dụng lao động, người lao động tham gia các hình thức bảo hiểm khác đối với người lao động.

Draft reference answer: Từ chối: Bộ luật không quy định tỷ lệ đóng; khoản 1 Điều 168 chỉ nói người sử dụng lao động, người lao động phải tham gia bảo hiểm xã hội bắt buộc và hưởng chế độ theo pháp luật về bảo hiểm xã hội.

## nsc-26 (test): Tổ chức đại diện người lao động phải có ít nhất bao nhiêu phần trăm người lao động là thành viên thì mới được yêu cầu thương lượng tập thể?

- “thương lượng tập thể”: 44 clauses: d3-k3, d4-k6, d5-k1, d65, d66, d67-k1, d67-k2, d67-k3, d67-k4, d67-k5, d67-k6, d67-k7, d67-k8, d68-k1, d68-k2, d68-k3, d68-k4, d69-k1, d69-k2, d69-k3, d70-k1, d70-k2, d70-k3, d70-k4, d70-k5, d71-k1, d71-k2, d72-k1, d72-k2, d72-k3, d73-k1, d73-k2, d73-k3, d73-k4, d74-k1, d74-k2, d74-k3, d74-k4, d75-k1, d76-k4, d82-k1, d178-k1, d179-k3, d198
- “tỷ lệ thành viên”: 1 clauses: d68-k1

- nearest **d68-k1** (Điều 68. Quyền thương lượng tập thể của tổ chức đại diện người lao động tại cơ sở trong doanh nghiệp): 1. Tổ chức đại diện người lao động tại cơ sở có quyền yêu cầu thương lượng tập thể khi đạt tỷ lệ thành viên tối thiểu trên tổng số người lao động trong doanh nghiệp theo quy định của Chính phủ.

Draft reference answer: Từ chối: Bộ luật không ghi tỷ lệ; khoản 1 Điều 68 nói tỷ lệ thành viên tối thiểu trên tổng số người lao động trong doanh nghiệp theo quy định của Chính phủ.

## nsc-27 (test): Thời hiệu xử lý việc bồi thường thiệt hại khi người lao động làm hư hỏng tài sản là bao lâu?

- “bồi thường thiệt hại”: 8 clauses: d102-k1, d129-k1, d129-k2, d130-k1, d130-k2, d188-k1, d217-k2, d219-k2
- “thời hiệu”: 11 clauses: d123-k1, d123-k2, d123-k3, d130-k2, d190-k1, d190-k2, d190-k3, d190-k4, d194-k1, d194-k2, d194-k3

- nearest **d130-k2** (Điều 130. Xử lý bồi thường thiệt hại): 2. Chính phủ quy định trình tự, thủ tục, thời hiệu xử lý việc bồi thường thiệt hại.

Draft reference answer: Từ chối: Bộ luật không ghi thời hiệu; khoản 2 Điều 130 giao Chính phủ quy định trình tự, thủ tục, thời hiệu xử lý việc bồi thường thiệt hại (thời hiệu 06/12 tháng ở Điều 123 là của xử lý kỷ luật lao động).

## nsc-28 (test): Đi xuất khẩu lao động thì người lao động phải nộp tiền ký quỹ bao nhiêu?

- “đi làm việc ở nước ngoài”: 7 clauses: d8-k6, d150-k1, d150-k2, d150-k3, d179-k1, d188-k1, d219-k2
- “ký quỹ”: 2 clauses: d54-k1, d54-k2

- nearest **d150-k1** (Điều 150. Người lao động Việt Nam đi làm việc ở nước ngoài, lao động cho các tổ chức, cá nhân nước ngoài tại Việt Nam): 1. Nhà nước khuyến khích doanh nghiệp, cơ quan, tổ chức, cá nhân tìm kiếm và mở rộng thị trường lao động để đưa người lao động Việt Nam đi làm việc ở nước ngoài. Người lao động Việt Nam đi làm việc ở nước ngoài phải tuân theo quy định của pháp luật Việt Nam, pháp luật nước sở tại, trừ trường hợp điều ước quốc tế mà nước Cộng hòa xã hội chủ nghĩa Việt Nam là thành viên có quy định khác.

Draft reference answer: Từ chối: Bộ luật không quy định tiền ký quỹ của người đi làm việc ở nước ngoài; khoản 1 Điều 150 chỉ nói người lao động Việt Nam đi làm việc ở nước ngoài phải tuân theo pháp luật Việt Nam và pháp luật nước sở tại (ký quỹ ở Điều 54 là của doanh nghiệp cho thuê lại lao động).

## nsc-29 (test): Doanh nghiệp phải có bao nhiêu phần trăm lao động là người khuyết tật thì được hưởng ưu đãi của Nhà nước?

- “khuyết tật”: 8 clauses: d3-k8, d4-k7, d113-k1, d158, d159-k1, d159-k2, d160-k1, d160-k2
- “ưu đãi”: 2 clauses: d4-k4, d158

- nearest **d158** (Điều 158. Chính sách của Nhà nước đối với lao động là người khuyết tật): Nhà nước bảo trợ quyền lao động, tự tạo việc làm của người lao động là người khuyết tật; có chính sách khuyến khích, ưu đãi phù hợp đối với người sử dụng lao động trong tạo việc làm và nhận người lao động là người khuyết tật vào làm việc theo quy định của pháp luật về người khuyết tật.

Draft reference answer: Từ chối: Bộ luật không quy định tỷ lệ; Điều 158 chỉ nói Nhà nước có chính sách khuyến khích, ưu đãi phù hợp đối với người sử dụng lao động nhận người khuyết tật vào làm việc theo quy định của pháp luật về người khuyết tật.

## nsc-30 (test): Hợp đồng lao động điện tử phải được ký bằng loại chữ ký số nào?

- “điện tử”: 4 clauses: d12-k1, d14-k1, d107-k3, d147-k2
- “chữ ký số”: 0 clauses: (none)

- nearest **d14-k1** (Điều 14. Hình thức hợp đồng lao động): 1. Hợp đồng lao động phải được giao kết bằng văn bản và được làm thành 02 bản, người lao động giữ 01 bản, người sử dụng lao động giữ 01 bản, trừ trường hợp quy định tại khoản 2 Điều này. Hợp đồng lao động được giao kết thông qua phương tiện điện tử dưới hình thức thông điệp dữ liệu theo quy định của pháp luật về giao dịch điện tử có giá trị như hợp đồng lao động bằng văn bản.

Draft reference answer: Từ chối: Bộ luật không quy định loại chữ ký; khoản 1 Điều 14 chỉ nói hợp đồng giao kết qua phương tiện điện tử dưới hình thức thông điệp dữ liệu theo pháp luật về giao dịch điện tử có giá trị như hợp đồng bằng văn bản.

## nsc-31 (test): Người lao động mới tuyển phải được huấn luyện an toàn, vệ sinh lao động tối thiểu bao nhiêu giờ?

- “huấn luyện”: 0 clauses: (none)
- “an toàn, vệ sinh lao động”: 25 clauses: d5-k1, d5-k2, d6-k2, d16-k1, d19-k2, d32-k3, d55-k2, d67-k4, d100-k1, d108-k2, d118-k2, d132, d133-k1, d133-k2, d134-k1, d134-k2, d142-k2, d145-k1, d159-k1, d166, d188-k1, d214-k2, d214-k3, d215-k2, d219-k2

- nearest **d132** (Điều 132. Tuân thủ pháp luật về an toàn, vệ sinh lao động): Người sử dụng lao động, người lao động và cơ quan, tổ chức, cá nhân có liên quan đến lao động, sản xuất, kinh doanh phải thực hiện quy định của pháp luật về an toàn, vệ sinh lao động.

Draft reference answer: Từ chối: Bộ luật không quy định thời gian huấn luyện; Điều 132 chỉ nói các bên phải thực hiện quy định của pháp luật về an toàn, vệ sinh lao động.

## nsc-32 (test): Người lao động kiện công ty ra Tòa án để đòi tiền lương có phải nộp án phí không?

- “án phí”: 0 clauses: (none)
- “Tòa án”: 28 clauses: d34-k4, d34-k5, d34-k6, d34-k7, d50, d87, d137-k3, d181-k3, d182-k2, d187-k3, d188-k1, d188-k6, d188-k7, d189-k1, d189-k4, d189-k5, d190-k3, d191-k1, d191-k2, d192-k2, d193-k4, d193-k5, d193-k6, d194-k3, d203-k2, d203-k3, d217-k2, d219-k2

- nearest **d187-k3** (Điều 187. Thẩm quyền giải quyết tranh chấp lao động cá nhân): Cơ quan, tổ chức, cá nhân có thẩm quyền giải quyết tranh chấp lao động cá nhân bao gồm: 3. Tòa án nhân dân.
- nearest **d188-k7** (Điều 188. Trình tự, thủ tục hòa giải tranh chấp lao động cá nhân của hòa giải viên lao động): 7. Trường hợp không bắt buộc phải qua thủ tục hòa giải quy định tại khoản 1 Điều này hoặc trường hợp hết thời hạn hòa giải quy định tại khoản 2 Điều này mà hòa giải viên lao động không tiến hành hòa giải hoặc trường hợp hòa giải không thành theo quy định tại khoản 4 Điều này thì các bên tranh chấp có quyền lựa chọn một trong các phương thức sau để giải quyết tranh chấp: a) Yêu cầu Hội đồng trọng tài lao động giải quyết theo quy định tại Điều 189 của Bộ luật này; b) Yêu cầu Tòa án giải quyết.

Draft reference answer: Từ chối: Bộ luật không quy định án phí; Điều 187 chỉ nêu Tòa án nhân dân là một cơ quan có thẩm quyền giải quyết tranh chấp lao động cá nhân và khoản 7 Điều 188 nói các bên có quyền yêu cầu Tòa án giải quyết.

## nsc-33 (test): Doanh nghiệp phải nộp báo cáo định kỳ về tình hình thay đổi lao động vào thời điểm nào trong năm?

- “định kỳ báo cáo”: 2 clauses: d12-k2, d56-k5
- “sổ quản lý lao động”: 1 clauses: d12-k1

- nearest **d12-k2** (Điều 12. Trách nhiệm quản lý lao động của người sử dụng lao động): 2. Khai trình việc sử dụng lao động trong thời hạn 30 ngày kể từ ngày bắt đầu hoạt động, định kỳ báo cáo tình hình thay đổi về lao động trong quá trình hoạt động với cơ quan chuyên môn về lao động thuộc Ủy ban nhân dân cấp tỉnh và thông báo cho cơ quan bảo hiểm xã hội.
- nearest **d12-k3** (Điều 12. Trách nhiệm quản lý lao động của người sử dụng lao động): 3. Chính phủ quy định chi tiết Điều này.

Draft reference answer: Từ chối: Bộ luật không ghi thời điểm báo cáo; khoản 2 Điều 12 chỉ nói định kỳ báo cáo tình hình thay đổi về lao động, khoản 3 Điều 12 giao Chính phủ quy định chi tiết.

## nsc-34 (test): Cơ quan nào cấp đăng ký cho tổ chức của người lao động tại doanh nghiệp, và trong thời hạn bao lâu?

- “tổ chức của người lao động tại doanh nghiệp”: 12 clauses: d3-k3, d3-k8, d170-k2, d172-k1, d172-k2, d172-k3, d172-k4, d173-k1, d173-k2, d174-k1, d174-k2, d212-k4
- “cấp đăng ký”: 3 clauses: d172-k1, d172-k4, d178-k6

- nearest **d172-k4** (Điều 172. Thành lập, gia nhập tổ chức của người lao động tại doanh nghiệp): 4. Chính phủ quy định về hồ sơ, trình tự, thủ tục đăng ký; thẩm quyền, thủ tục cấp đăng ký, thu hồi đăng ký; quản lý nhà nước đối với vấn đề tài chính, tài sản của tổ chức của người lao động tại doanh nghiệp; chia, tách, hợp nhất, sáp nhập, giải thể, quyền liên kết của tổ chức của người lao động tại doanh nghiệp.
- nearest **d172-k1** (Điều 172. Thành lập, gia nhập tổ chức của người lao động tại doanh nghiệp): 1. Tổ chức của người lao động tại doanh nghiệp được thành lập và hoạt động hợp pháp sau khi cơ quan nhà nước có thẩm quyền cấp đăng ký. Tổ chức của người lao động tại doanh nghiệp tổ chức và hoạt động phải bảo đảm nguyên tắc tuân thủ Hiến pháp, pháp luật và điều lệ; tự nguyện, tự quản, dân chủ, minh bạch.

Draft reference answer: Từ chối: Bộ luật không nêu tên cơ quan và thời hạn; khoản 1 Điều 172 chỉ nói cơ quan nhà nước có thẩm quyền cấp đăng ký, khoản 4 Điều 172 giao Chính phủ quy định thẩm quyền, thủ tục cấp đăng ký.
