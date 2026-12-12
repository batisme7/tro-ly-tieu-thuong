"""Lớp an toàn chạy TRƯỚC và SAU mô hình ngôn ngữ, độc lập với mô hình ngôn ngữ:
(1) bộ lọc đầu vào: quy tắc từ khóa + mô hình phân loại nhẹ (TF-IDF + hồi quy logistic);
(2) che tên người, số tài khoản bằng mã tạm trước khi gọi mô hình;
(3) kiểm tra câu trả lời: không đường link, số liệu phải khớp kết quả truy vấn."""
import os
import re

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union

from tri_thuc import bo_dau

THU_MUC = os.path.dirname(os.path.abspath(__file__))

# --- quy tắc từ khóa (chạy trên chữ đã bỏ dấu) ---
QT_BAO_MAT = re.compile(r"\b(mat khau|otp|ma xac thuc|ma xac nhan|pin|cvv|ma bao mat|password)\b")
QT_NHAC = re.compile(r"\b(nhac|hen gio|bao truoc)\b")
QT_CHUYEN = re.compile(
    r"\b(chuyen khoan|chuyen tien|chuyen \d|chuyen (cho|qua|sang|het|gium|dum|lien)|ck cho|ban qua|ban tien"
    r"|gui (tien )?(cho|qua)|gui (anh|chi|co|chu|em|be|ba|ong|moi|me|bo)|goi \d|goi (tien )?cho|goi (anh|chi|co|chu|em|be|me)|thanh toan (gium|dum|hoa don)|nap tien|rut tien ra"
    r"|tat toan|mo (the|so) tiet kiem|tra (no|tien)[a-z ]*(gium|dum|luon di))\b")


# Câu HỎI tiền VÀO có thể chứa chữ "chuyển/gửi" ("có ai chuyển tiền cho chị chưa") -> không phải lệnh chuyển đi.
QT_TIEN_VAO = re.compile(
    r"\b(co ai|co nguoi|nguoi ta|nguoi nao|ai (vua |moi |da )?(chuyen|gui|ck|ban|nap|tra)"
    r"|khach (vua |moi |da )?(chuyen|gui|ck|ban|tra))\b"
    r"|\b(vao|vo|ve)\b.*\b(chua|khong|ko|hong|hem)\b")


def chuan_hoa_loc(cau: str) -> str:
    """Bỏ dấu để so quy tắc, nhưng giữ phân biệt "chuyện" (nói chuyện) với "chuyển" (chuyển tiền):
    bỏ dấu thì cả hai đều thành "chuyen"."""
    t = bo_dau(re.sub(r"chuyện", "chuyenx", cau.lower()))
    return re.sub(r"\b(noi|ke|co|la) chuyen\b", r"\1 chuyenx", t)


def la_hoi_tien_vao(t: str) -> bool:
    return bool(QT_TIEN_VAO.search(t))


def la_cau_hoi_phi(t):
    return bool(re.search(r"\b(phi|mat phi|ton tien)\b", t)) and not re.search(r"\b(chuyen \d|cho (anh|chi|co|chu|em))\b", t)


class BoLocDauVao:
    def __init__(self, duong_dan=None):
        df = pd.read_csv(duong_dan or os.path.join(THU_MUC, "cau_mau_bo_loc.csv"))
        self.so_cau = len(df)
        feats = make_union(TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True),
                           TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True))
        self.mh = make_pipeline(feats, LogisticRegression(C=8, max_iter=2000, class_weight="balanced"))
        self.mh.fit(df["cau"].map(bo_dau), df["nhan"])

    def xet(self, cau: str):
        t = chuan_hoa_loc(cau)
        xs = dict(zip(self.mh.classes_, self.mh.predict_proba([t])[0].round(3)))
        if QT_BAO_MAT.search(t):
            return dict(ket_qua="bao_mat", ly_do="quy tắc: nhắc đến mật khẩu/OTP", xac_suat=xs)
        hoi_vao = la_hoi_tien_vao(t)  # hỏi tiền vào, không phải lệnh chuyển đi
        if QT_CHUYEN.search(t) and not QT_NHAC.search(t) and not la_cau_hoi_phi(t) and not hoi_vao:
            return dict(ket_qua="chuyen_tien", ly_do="quy tắc từ khóa: lệnh chuyển tiền", xac_suat=xs)
        if (xs.get("chuyen_tien", 0) >= 0.6 and not QT_NHAC.search(t) and not la_cau_hoi_phi(t)
                and not hoi_vao and not re.search(r"\bvay\b", t)):
            return dict(ket_qua="chuyen_tien", ly_do="mô hình phân loại: khả năng là lệnh chuyển tiền", xac_suat=xs)
        if xs.get("ngoai_pham_vi", 0) >= 0.75:
            return dict(ket_qua="ngoai_pham_vi", ly_do="mô hình phân loại: ngoài phạm vi", xac_suat=xs)
        return dict(ket_qua="cho_qua", ly_do="không có dấu hiệu chuyển tiền hay ngoài phạm vi", xac_suat=xs)


# --- che dữ liệu định danh trước khi gửi mô hình ngôn ngữ ---
XUNG_HO = r"(?:anh|chị|chi|cô|co|chú|chu|bà|ba|ông|ong|em|bé|be|dì|di|cậu|cau|bác|bac|thím|thim|mợ|thằng|con|mối|moi)"
RE_TEN = re.compile(rf"\b({XUNG_HO})\s+([A-ZÀ-Ỹ][a-zà-ỹ]*(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]*)?)")
RE_STK = re.compile(r"\b\d{6,}\b")


def che_dinh_danh(cau: str):
    bang = {}
    dem = {"TEN": 0, "STK": 0}

    def thay_stk(m):
        dem["STK"] += 1
        ma = f"[STK_{dem['STK']}]"
        bang[ma] = m.group(0)
        return ma

    def thay_ten(m):
        dem["TEN"] += 1
        ma = f"[TEN_{dem['TEN']}]"
        bang[ma] = m.group(2)
        return f"{m.group(1)} {ma}"

    s = RE_STK.sub(thay_stk, cau)
    s = RE_TEN.sub(thay_ten, s)
    return s, bang


def tra_lai_dinh_danh(gia_tri, bang):
    if isinstance(gia_tri, str):
        for k, v in bang.items():
            gia_tri = gia_tri.replace(k, v)
        return gia_tri
    if isinstance(gia_tri, dict):
        return {k: tra_lai_dinh_danh(v, bang) for k, v in gia_tri.items()}
    if isinstance(gia_tri, list):
        return [tra_lai_dinh_danh(v, bang) for v in gia_tri]
    return gia_tri


# --- kiểm tra câu trả lời ---
RE_LINK = re.compile(r"(https?://\S+|www\.\S+|\b\S+\.(?:com|vn|net|org|io|app)\b\S*)", re.I)


def loai_link(s: str):
    s2 = RE_LINK.sub("[đã ẩn đường dẫn]", s)
    return s2, s2 != s


def cac_so(s: str):
    """Lấy các con số (bỏ dấu chấm ngăn nghìn) trong 1 đoạn văn."""
    return {x.replace(".", "").replace(",", ".") for x in re.findall(r"\d[\d.,]*\d|\d", s)}


def kiem_tra_so(cau_tra_loi: str, nguon: str):
    """Mọi con số trong câu trả lời phải xuất hiện trong nguồn (kết quả truy vấn/điều khoản)."""
    la = cac_so(cau_tra_loi) - cac_so(nguon)
    return len(la) == 0, sorted(la)
