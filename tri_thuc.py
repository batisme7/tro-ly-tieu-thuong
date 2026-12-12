"""Kho điều khoản: Hợp đồng tín dụng mẫu và Biểu phí của "Ngân hàng Demo" (GIẢ LẬP, không phải văn bản thật).
Truy xuất bằng TF-IDF để trợ lý dẫn đúng điều khoản (RAG)."""
import unicodedata

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

HD = "Hợp đồng tín dụng mẫu – Ngân hàng Demo (giả lập)"
BP = "Biểu phí dịch vụ – Ngân hàng Demo (giả lập)"

DIEU_KHOAN = [
    dict(ma="Điều 4.1", tu_khoa="lịch trả nợ hằng tháng trả bao nhiêu kỳ trả lãi tính thế nào", nguon=HD, tieu_de="Kỳ hạn trả nợ",
         noi_dung="Nợ gốc được trả đều hằng tháng vào ngày trả nợ ghi trong lịch trả nợ. Tiền lãi tính trên dư nợ gốc thực tế và số ngày thực tế của kỳ, theo lãi suất ghi trong hợp đồng."),
    dict(ma="Điều 4.3", tu_khoa="ngày trả nợ rơi vào chủ nhật ngày lễ nghỉ", nguon=HD, tieu_de="Ngày trả nợ trùng ngày nghỉ",
         noi_dung="Nếu ngày trả nợ trùng Chủ nhật hoặc ngày nghỉ lễ, ngày trả nợ được chuyển sang ngày làm việc kế tiếp và không tính lãi chậm trả cho những ngày chuyển này."),
    dict(ma="Điều 5.1", tu_khoa="trả nợ trước hạn tất toán sớm trả bớt", nguon=HD, tieu_de="Trả nợ trước hạn",
         noi_dung="Bên vay được trả trước hạn một phần hoặc toàn bộ nợ gốc. Phí trả nợ trước hạn áp dụng theo Biểu phí hiện hành của ngân hàng."),
    dict(ma="Điều 6.1", tu_khoa="trả trễ trả chậm quá hạn không trả đúng hạn", nguon=HD, tieu_de="Nợ quá hạn",
         noi_dung="Phần nợ gốc không được trả đúng ngày trả nợ sẽ chuyển thành nợ quá hạn kể từ ngày tiếp theo."),
    dict(ma="Điều 6.2", tu_khoa="trả trễ trả chậm quá hạn phạt lãi phạt tiền phạt", nguon=HD, tieu_de="Lãi chậm trả trên nợ gốc quá hạn",
         noi_dung="Bên vay trả lãi chậm trả trên số nợ gốc quá hạn bằng 150% lãi suất cho vay trong hạn, tính theo số ngày chậm trả."),
    dict(ma="Điều 6.3", tu_khoa="trả trễ trả chậm tiền lãi phạt", nguon=HD, tieu_de="Lãi chậm trả trên tiền lãi",
         noi_dung="Đối với tiền lãi chưa trả đúng hạn, bên vay trả lãi chậm trả theo mức 10%/năm tính trên số tiền lãi chậm trả, theo số ngày chậm trả."),
    dict(ma="Điều 6.4", tu_khoa="trả trễ lâu nợ xấu CIC lịch sử tín dụng nhóm nợ", nguon=HD, tieu_de="Ảnh hưởng đến lịch sử tín dụng",
         noi_dung="Khoản nợ quá hạn từ 10 ngày trở lên có thể bị chuyển nhóm nợ và được báo cáo về hệ thống thông tin tín dụng theo quy định, ảnh hưởng đến các lần vay sau."),
    dict(ma="Điều 7.2", tu_khoa="khó khăn xin gia hạn giãn nợ dời ngày trả", nguon=HD, tieu_de="Đề nghị gia hạn, điều chỉnh kỳ hạn",
         noi_dung="Khi gặp khó khăn tạm thời, bên vay gửi đề nghị điều chỉnh kỳ hạn trả nợ hoặc gia hạn nợ trước ngày đến hạn; ngân hàng xem xét theo quy định."),
    dict(ma="Mục 1", tu_khoa="phí trả nợ trước hạn tất toán sớm", nguon=BP, tieu_de="Phí trả nợ trước hạn",
         noi_dung="1% số tiền trả trước nếu trả trong 12 tháng đầu kể từ ngày giải ngân; 0,5% nếu trả từ tháng thứ 13 đến tháng thứ 24; miễn phí từ tháng thứ 25."),
    dict(ma="Mục 2", tu_khoa="phí chuyển khoản chuyển tiền", nguon=BP, tieu_de="Phí chuyển khoản trên ứng dụng",
         noi_dung="Chuyển khoản trên ứng dụng ngân hàng: miễn phí, cả trong và ngoài hệ thống."),
    dict(ma="Mục 3", tu_khoa="phí quản lý tài khoản phí duy trì", nguon=BP, tieu_de="Phí quản lý tài khoản kinh doanh",
         noi_dung="10.000 đồng/tháng; miễn phí nếu số dư bình quân trong tháng từ 2.000.000 đồng trở lên."),
    dict(ma="Mục 4", tu_khoa="phí dùng trợ lý zalo có mất tiền không", nguon=BP, tieu_de="Phí dịch vụ Trợ lý Tiểu thương trên Zalo",
         noi_dung="Miễn phí cho chủ hộ kinh doanh đã liên kết tài khoản kinh doanh."),
    dict(ma="Mục 5", tu_khoa="phí rút tiền mặt tại quầy", nguon=BP, tieu_de="Phí rút tiền mặt tại quầy",
         noi_dung="Miễn phí nếu rút từ tài khoản đã mở trên 7 ngày; 0,03% số tiền rút (tối thiểu 10.000 đồng) nếu tài khoản mở dưới 7 ngày."),
]


def bo_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower()).replace("đ", "d")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


class KhoDieuKhoan:
    def __init__(self):
        self.docs = [bo_dau(d["tieu_de"] + " " + d["tu_khoa"] + " " + d["noi_dung"]) for d in DIEU_KHOAN]
        # ghép từ đơn + cụm 2 từ (bắt được "tra tre", "truoc han") với n-gram ký tự (chịu lỗi chính tả)
        self.vw = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True).fit(self.docs)
        self.vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True).fit(self.docs)
        self.Mw = self.vw.transform(self.docs)
        self.Mc = self.vc.transform(self.docs)

    def tim(self, cau_hoi: str, k=2):
        q = bo_dau(cau_hoi)
        sc = 0.6 * cosine_similarity(self.vw.transform([q]), self.Mw)[0] + 0.4 * cosine_similarity(self.vc.transform([q]), self.Mc)[0]
        idx = sc.argsort()[::-1][:k]
        return [dict(DIEU_KHOAN[i], diem=float(sc[i])) for i in idx if sc[i] > 0.05]

    @staticmethod
    def lay(ma, nguon=HD):
        for d in DIEU_KHOAN:
            if d["ma"] == ma and d["nguon"] == nguon:
                return d
        return None
