# Trợ lý Tiểu thương – Ngân hàng ngay trong khung chat Zalo

Bản mẫu **Cấp 3 – MVP chạy được** của đội **Xì Mi**, cuộc thi AIC 2026 (Nhóm 2 – Trải nghiệm khách hàng và dịch vụ ngân hàng số).

Trợ lý AI giúp chủ hộ kinh doanh ít kỹ năng số hỏi ngân hàng bằng tin nhắn chữ hoặc tin thoại tiếng Việt:
tra tiền vào theo số tiền và khung giờ, tổng kết tiền vào, xem khoản vay và biểu phí, đặt lời nhắc (hiểu cả ngày Âm lịch),
gợi ý đúng lúc nhờ học máy phân cụm hộ theo nhịp dòng tiền.

> “Ngân hàng Demo” là tên giả định. Giao diện không dùng logo Zalo hay logo ngân hàng thật.
> **Dữ liệu 100% giả lập bằng code**; hợp đồng mẫu và biểu phí là văn bản giả lập. Không dùng dữ liệu thật của khách hàng.

## Ba nguyên tắc
1. AI chỉ đọc dữ liệu. Hệ thống **không có hàm chuyển tiền** để gọi nhầm.
2. Mọi lệnh chuyển tiền vẫn xác thực trong app ngân hàng.
3. Con số lấy từ truy vấn (hàm nghiệp vụ), không do AI tự viết.

## Đường đi của một tin nhắn (5 bước)
| Bước | Việc | File |
|---|---|---|
| 1 | Giọng nói → chữ (Gemini) | `ai_gemini.py` |
| 2 | Bộ lọc đầu vào: quy tắc từ khóa + TF-IDF/hồi quy logistic, chặn lệnh chuyển tiền, câu hỏi mật khẩu/OTP | `an_toan.py`, `cau_mau_bo_loc.csv` |
| 3 | Che tên người, số tài khoản bằng mã tạm → mô hình ngôn ngữ hiểu ý định, xuất tham số có cấu trúc | `an_toan.py`, `ai_gemini.py` |
| 4 | Gọi hàm chỉ đọc: tra tiền vào, tổng kết, khoản vay, điều khoản (RAG), quy đổi Âm–Dương lịch | `nghiep_vu.py`, `tri_thuc.py`, `am_lich.py` |
| 5 | Ghép câu trả lời theo mẫu cố định, kiểm tra tự động: không đường link, số liệu khớp nguồn | `tro_ly.py`, `an_toan.py` |

Các file khác: `du_lieu.py` (sinh dữ liệu giả lập 300 hộ), `phan_cum.py` (K-means và gợi ý đúng lúc),
`y_dinh_du_phong.py` (bộ hiểu ý định dự phòng khi mất mạng), `app.py` (giao diện Streamlit),
`bo_cau_kiem_thu_mau.csv` (mẫu bộ câu kiểm thử).

## Hướng dẫn dùng thử
1. Mở đường dẫn web app, chọn hộ mẫu ở thanh bên trái: chị Lan (quán bún), anh Tâm (tạp hóa), cô Hoa (sạp vải, mới mở 4 tháng).
2. Bấm câu hỏi gợi ý, nhắn chữ hoặc bấm micro để ghi âm.
3. Bật **Chế độ minh bạch** để xem từng bước xử lý: ý định, tham số, hàm được gọi, kết quả, kiểm tra tự động.
4. Tab **Phân cụm hộ**: biểu đồ K-means 300 hộ. Tab **Đo kiểm**: đo độ chính xác hiểu ý định và thời gian trả lời.

## Triển khai trên Streamlit Community Cloud (miễn phí)
1. Đưa toàn bộ file trong thư mục này lên repo GitHub.
2. Vào share.streamlit.io → **Create app** → chọn repo `tro-ly-tieu-thuong`, nhánh `main`, file `app.py`.
3. Mở **Advanced settings**: chọn Python 3.12; ô **Secrets** dán:
   ```toml
   GEMINI_API_KEY = "dán-khóa-của-đội-vào-đây"
   ```
4. Bấm **Deploy**. Không có khóa thì app vẫn chạy bằng bộ dự phòng (quy tắc).

**Không bao giờ ghi khóa API vào file trong repo.** Khóa chỉ nằm trong mục Secrets của Streamlit.

## Chế độ dự phòng (khi mất mạng hoặc hết lượt gọi)
- Bật **📴 Chế độ dự phòng** ở thanh bên: ý định được hiểu bằng quy tắc; câu trả lời vẫn tính từ hàm nghiệp vụ như bình thường.
- Tin thoại: app dùng bản chép đã lưu. Ở tab Đo kiểm → mục B, chép lời các file ghi âm demo rồi tải `ban_ghi_demo.json`,
  đưa file này lên repo để các file đó vẫn chạy khi không gọi được AI.
- Gemini bị giới hạn lượt gọi thì app tự chờ rồi thử lại, quá vài giây thì tự chuyển sang bộ dự phòng.

## Công cụ AI trong sản phẩm (cho Phụ lục khai báo)
| Công cụ | Chức năng | Dữ liệu đưa vào | Giới hạn đã biết |
|---|---|---|---|
| Gemini API (Google), tên mô hình `gemini-flash-latest` | Chuyển giọng nói thành chữ; hiểu ý định; diễn đạt điều khoản | Giọng nói của thành viên đội; câu hỏi đã che tên, số tài khoản; điều khoản giả lập | Có thể nghe sai khi ồn, giọng địa phương; không tự viết con số |
| K-means (scikit-learn), đội tự huấn luyện | Phân cụm hộ theo nhịp dòng tiền | Dữ liệu giả lập 300 hộ | Kiểu hộ sinh có chủ đích; chưa kiểm chứng trên dữ liệu thật |
| TF-IDF + hồi quy logistic (scikit-learn), đội tự huấn luyện | Lọc đầu vào: lệnh chuyển tiền, câu ngoài phạm vi | Câu mẫu do đội soạn | Câu lạ có thể lọt; luôn kèm quy tắc từ khóa |
