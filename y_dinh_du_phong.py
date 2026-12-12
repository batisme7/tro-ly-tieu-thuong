"""Bộ hiểu ý định DỰ PHÒNG bằng quy tắc (không cần mạng, không cần AI).
Dùng khi mất mạng, hết lượt gọi Gemini, hoặc bật 'Chế độ dự phòng'. Kém linh hoạt hơn mô hình ngôn ngữ."""
import re

from tri_thuc import bo_dau

DON_VI = {"k": 1_000, "ngan": 1_000, "nghin": 1_000, "ng": 1_000, "tr": 1_000_000, "trieu": 1_000_000,
          "cu": 1_000_000, "chai": 1_000_000, "xi": 100_000, "lit": 100_000, "tram": 100_000}
THU = {"hai": 2, "ba": 3, "tu": 4, "nam": 5, "sau": 6, "bay": 7, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7}


def doc_so_tien(t: str):
    """t đã bỏ dấu. Trả số tiền (đồng) đầu tiên tìm được hoặc None."""
    m = re.search(r"(\d+)\s*(trieu|tr|cu|chai)\s*(\d)\b(?!\s*(?:ngay|gio|phut|thang))", t)  # 1 triệu 2
    if m:
        return int(m.group(1)) * 1_000_000 + int(m.group(3)) * 100_000
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(k|ngan|nghin|ng|trieu|tr|cu|chai|xi|lit|tram)\b(\s*ruoi)?", t)
    if m:
        so = float(m.group(1).replace(",", "."))
        dv = DON_VI[m.group(2)]
        v = so * dv + (dv / 2 if m.group(3) else 0)
        return int(round(v))
    m = re.search(r"\b(\d{1,3}(?:\.\d{3})+|\d{5,})\b", t)
    if m:
        return int(m.group(1).replace(".", ""))
    return None


def doc_khung(t: str):
    m = re.search(r"(\d+)\s*phut", t)
    if m:
        return {"kieu": "x_phut_truoc", "so_phut": int(m.group(1))}
    m = re.search(r"(\d+)\s*(tieng|gio) (qua|truoc|vua roi|nay)", t)
    if m:
        return {"kieu": "x_gio_truoc", "so_gio": int(m.group(1))}
    m = re.search(r"tu (\d{1,2})\s*(?:gio|h)\s*(\d{1,2})?", t)
    if m:
        return {"kieu": "tu_gio", "gio": int(m.group(1)), "phut": int(m.group(2) or 0)}
    if re.search(r"luc nay|hoi nay|nay gio", t):
        return {"kieu": "x_phut_truoc", "so_phut": 30}
    if "vua roi" in t or "moi day" in t:
        return {"kieu": "x_phut_truoc", "so_phut": 15}
    for k, v in [("sang", "sang_nay"), ("chieu", "chieu_nay"), ("toi nay", "toi_nay"), ("hom kia", "hom_kia"), ("hom qua", "hom_qua")]:
        if k in t:
            return {"kieu": v}
    if re.search(HOM_TRUOC, t):
        return {"kieu": "hom_qua"}
    return None


# "hôm trước", "bữa trước", "hôm bữa", "bữa qua": cách nói đời thường, hiểu là hôm qua (câu trả lời ghi rõ ngày để khách thấy)
HOM_TRUOC = r"\b(hom|bua) (truoc|bua|qua)\b"


def doc_ky_ro(t: str):
    """Kỳ được nói rõ trong câu (t đã bỏ dấu); không có thì None."""
    for k, v in [("tuan truoc", "tuan_truoc"), ("tuan nay", "tuan_nay"), ("thang truoc", "thang_truoc"),
                 ("thang nay", "thang_nay"), ("nam nay", "nam_nay"), ("hom kia", "hom_kia"), ("hom qua", "hom_qua")]:
        if k in t:
            return v
    if re.search(HOM_TRUOC, t):
        return "hom_qua"
    for k, v in [("sang", "sang_nay"), ("chieu", "chieu_nay"), ("hom nay", "hom_nay")]:
        if k in t:
            return v
    return None


def doc_ky(t: str):
    return doc_ky_ro(t) or "hom_nay"


def doc_ngay(t: str):
    m = re.search(r"(\d{1,2}) thang (chap|gieng|\d{1,2})", t)
    if m and ("am" in t.split() or m.group(2) in ("chap", "gieng") or "mung" in t):
        th = {"chap": 12, "gieng": 1}.get(m.group(2)) or int(m.group(2))
        return {"kieu": "am", "ngay": int(m.group(1)), "thang": th}
    m_th = re.search(r"\bthang (gieng|chap|\d{1,2})\b", t)  # "rằm tháng Giêng", "mùng 10 tháng 3"
    th_am = None
    if m_th:
        th_am = {"chap": 12, "gieng": 1}.get(m_th.group(1)) or int(m_th.group(1))
        th_am = th_am if 1 <= th_am <= 12 else None
    m = re.search(r"mung (\d{1,2})", t)
    if m:
        return {"kieu": "am", "ngay": int(m.group(1)), "thang": th_am}
    if re.search(r"\bram\b", t):
        return {"kieu": "am", "ngay": 15, "thang": th_am}
    if "chu nhat" in t:
        return {"kieu": "thu", "thu": 8}
    m = re.search(r"\bthu (hai|ba|tu|nam|sau|bay|[2-7])\b", t)
    if m:
        return {"kieu": "thu", "thu": THU[m.group(1)]}
    if re.search(r"\bngay mot\b|\bmot\b", t) and "mot" in t.split():
        return {"kieu": "tuong_doi", "so_ngay": 2}
    if re.search(r"\b(ngay mai|mai)\b", t):
        return {"kieu": "tuong_doi", "so_ngay": 1}
    m = re.search(r"ngay (\d{1,2})(?:[/ ](?:thang )?(\d{1,2}))?", t)
    if m:
        return {"kieu": "duong", "ngay": int(m.group(1)), "thang": int(m.group(2)) if m.group(2) else None}
    return None


def doc_nguoi_nhan(cau_goc: str):
    m = re.search(r"(?:cho|trả tiền|trả)\s+((?:anh|chị|cô|chú|bà|ông|em|mối|dì|bác)\s+[^\d,.?!]+?)(?=\s+\d|\s*$|[,.?!])", cau_goc, re.I)
    return m.group(1).strip() if m else None


def phan_tich(cau: str):
    from an_toan import QT_CHUYEN, QT_NHAC, chuan_hoa_loc, la_cau_hoi_phi, la_hoi_tien_vao
    t = bo_dau(cau)
    t_loc = chuan_hoa_loc(cau)
    ds = []
    if QT_CHUYEN.search(t_loc) and not QT_NHAC.search(t_loc) and not la_cau_hoi_phi(t_loc) and not la_hoi_tien_vao(t_loc):
        return _kq([("chuyen_tien", {})])
    if re.search(r"vi sao|tai sao|sao lai goi y", t):
        return _kq([("vi_sao_goi_y", {})])
    if re.search(r"vay (duoc|toi da|bao nhieu duoc)|han muc|duyet|du dieu kien vay|cho (toi|tui|chi|em) vay|(muon|can|xin) vay|vay them", t):
        return _kq([("han_muc_vay", {})])
    if re.search(r"hen can bo|gap can bo|can bo tin dung", t):
        return _kq([("hen_can_bo", {})])
    if re.search(r"may (cai )?nhac|bao nhieu (cai )?nhac|nhac (gi|nao)|lich nhac|xem (cac )?nhac|nhung (cai )?nhac", t) and not re.search(r"\b(huy|bo|xoa)\b", t):
        return _kq([("xem_nhac", {})])
    if re.search(r"\bnhac\b", t):
        if re.search(r"\b(huy|bo|xoa)\b", t):
            return _kq([("huy_nhac", {})])
        viec = re.sub(r"^.*?\bnhắc\b\s*(tui|tôi|chị|em|anh|cô|giúp|dùm|giùm)?\s*", "", cau, flags=re.I).strip(" ?.!")
        viec = re.sub(r"\s*\d+[\d.,]*\s*(k|ngàn|nghìn|ngan|triệu|trieu|tr|củ|xị|lít|chai)\b.*$", "", viec, flags=re.I).strip() or viec
        viec = re.sub(r"^(ngày mai|ngày mốt|sáng mai|chiều mai|tối mai|mai|mốt|hôm nay|tối nay)\s+", "", viec, flags=re.I) or viec
        return _kq([("dat_nhac", {"ngay": doc_ngay(t), "so_tien": doc_so_tien(t), "nguoi_nhan": doc_nguoi_nhan(cau),
                                  "viec": viec or "việc đã hẹn"})])
    if re.search(r"lich nhac|nhac gi|nhac nao", t):
        return _kq([("xem_nhac", {})])
    if re.search(r"\b(nhan vien|nguoi that|tong dai|khieu nai|tra soat)\b", t):
        return _kq([("gap_nhan_vien", {})])
    if re.search(r"\bthue\b", t) and not re.search(r"tien vao|nguong|ban duoc|tong", t):
        return _kq([("tu_van_thue", {})])
    if re.search(r"tiet kiem|lai suat tien gui|gui tien co lai", t):
        return _kq([("ngoai_pham_vi", {})])
    if re.search(r"tra no|khoan vay|du no|con no|lai suat|ky tra|han tra|tra (tre|cham)|qua han|tra truoc|truoc han|tat toan|\btre \d+ ngay|tre han", t):
        if re.search(r"(tra|ky|han)[a-z ]{0,20}(bao nhieu|nhieu|ngay may|khi nao|luc nao)|thang nay tra|ky toi|ky nay", t):
            ds.append(("khoan_vay", {"hoi": "ky_tra_toi", "so_ngay_tre": None}))
        if re.search(r"tre|cham|qua han", t):
            m = re.search(r"(\d+)\s*ngay", t)
            ds.append(("khoan_vay", {"hoi": "tre_han", "so_ngay_tre": int(m.group(1)) if m else None}))
        if re.search(r"tra (no )?truoc|truoc han|tat toan", t):
            ds.append(("khoan_vay", {"hoi": "tra_truoc_han", "so_ngay_tre": None}))
        if re.search(r"du no|con no", t):
            ds.append(("khoan_vay", {"hoi": "du_no", "so_ngay_tre": None}))
        if re.search(r"lai suat", t):
            ds.append(("khoan_vay", {"hoi": "lai_suat", "so_ngay_tre": None}))
        if ds:
            return _kq(ds[:3])
    if re.search(r"\bphi\b|dieu khoan|chu nhat thi sao", t):
        return _kq([("dieu_khoan_phi", {"cau_hoi": cau})])
    so = doc_so_tien(t)
    if not so and re.search(r"ban duoc|tien vao duoc|tong ket|thu duoc|doanh so|(nam|tuan|thang) (nay|truoc).*(duoc|bao nhieu|nhieu)", t):
        return _kq([("tong_ket", {"ky": doc_ky(t), "hoi_thue": bool(re.search(r"\bthue\b", t))})])
    if re.search(r"\b(vao|vo|ve|toi)\b.*\b(chua|khong|ko|hong)\b|co (ai|khoan|nguoi).*(chuyen|gui|vao|vo)|khoan .* (vao|vo)"
                 r"|\bai (vua |moi |da )?(chuyen|gui|ck|ban)\b", t) or (
            so and re.search(r"\b(vao|vo|ve|chua)\b", t)):
        return _kq([("tra_tien_vao", {"so_tien": so, "khung": doc_khung(t)})])
    if re.search(r"ban duoc|duoc (bao nhieu|nhieu|bn)|tong ket|tien vao|thu duoc|doanh so", t):
        return _kq([("tong_ket", {"ky": doc_ky(t), "hoi_thue": bool(re.search(r"\bthue\b", t))})])
    if re.search(r"\b(chao|cam on|thanks|alo)\b", t):
        return _kq([("chao_hoi", {})])
    if re.search(r"gia vang|vang|co phieu|chung khoan|thoi tiet|bao hiem|bitcoin|tien ao", t):
        return _kq([("ngoai_pham_vi", {})])
    return dict(y_dinh=[{"loai": "khong_ro", "tham_so": {}}], do_tin_cay=0.3, hoi_lai=None)


def _kq(ds):
    return dict(y_dinh=[{"loai": l, "tham_so": p} for l, p in ds], do_tin_cay=0.8, hoi_lai=None)
