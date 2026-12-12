"""Đường ống xử lý 1 tin nhắn (đúng 5 bước như đề án):
(1) giọng nói -> chữ (ở giao diện), (2) bộ lọc đầu vào, (3) che định danh + mô hình ngôn ngữ hiểu ý định,
(4) gọi hàm CHỈ ĐỌC, (5) ghép câu trả lời theo mẫu cố định, kiểm tra tự động (không link, số khớp nguồn)."""
import json
import re
import time
import uuid
from datetime import date, datetime, timedelta

import an_toan
import nghiep_vu as nv
from du_lieu import HO_MAU
from tri_thuc import bo_dau
from y_dinh_du_phong import doc_khung, doc_ky_ro, doc_so_tien, phan_tich

CHAO = ("Chào {goi} {ten}! Em là **trợ lý AI** của Ngân hàng Demo (không phải nhân viên thật). "
        "Em chỉ xem thông tin giúp {goi}: **không chuyển tiền** trong Zalo, **không bao giờ hỏi mật khẩu hay mã OTP**, "
        "**không gửi đường link**. {Goi} cứ nhắn chữ hoặc gửi tin thoại nha.")

PHUT_XAC_THUC = 10  # tầng 3: hiệu lực 10 phút sau khi xác thực sinh trắc trong app


def viet_hoa(s):
    return s[:1].upper() + s[1:]


def trong_gio_lam_viec(now: datetime):
    return now.isoweekday() <= 6 and (7, 30) <= (now.hour, now.minute) < (17, 0)


def ngay_lam_viec_ke(now: datetime):
    d = now.date() + timedelta(days=1)
    while d.isoweekday() == 7:
        d += timedelta(days=1)
    return d


KY_HOP_LE = {"hom_nay", "sang_nay", "chieu_nay", "hom_qua", "hom_kia", "tuan_nay", "tuan_truoc", "thang_nay", "thang_truoc", "nam_nay"}
HOI_VAY_HOP_LE = {"ky_tra_toi", "du_no", "tre_han", "tra_truoc_han", "lai_suat"}


def _so_nguyen(x):
    """Ép về số nguyên; chấp nhận "150000", "150k", "3 triệu". Không đọc được thì None."""
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return int(x)
    if isinstance(x, str):
        t = bo_dau(x).strip()
        if re.fullmatch(r"\d+", t):
            return int(t)
        return doc_so_tien(t)
    return None


def _lam_sach_moc(d, khoa_so):
    """Mốc ngày/khung giờ phải là dict; các trường số phải ép được về số nguyên."""
    if not isinstance(d, dict) or not isinstance(d.get("kieu"), str):
        return None
    d = dict(d)
    for k in khoa_so:
        if k in d and d[k] is not None:
            v = _so_nguyen(d[k])
            if v is None:
                return None
            d[k] = v
    return d


def lam_sach_y_dinh(ds):
    """Mô hình ngôn ngữ có thể trả sai kiểu ("150k", "thứ Sáu" thay vì số/đối tượng). Làm sạch trước khi gọi hàm,
    trường nào hỏng thì bỏ (để trợ lý hỏi lại) chứ không để ứng dụng báo lỗi."""
    out = []
    for y in ds or []:
        if not isinstance(y, dict):
            continue
        p = y.get("tham_so") if isinstance(y.get("tham_so"), dict) else {}
        p = dict(p)
        for k in ("so_tien", "so_ngay_tre"):
            if k in p:
                p[k] = _so_nguyen(p[k])
        if "khung" in p:
            p["khung"] = _lam_sach_moc(p["khung"], ("so_phut", "so_gio", "gio", "phut"))
        if "ngay" in p:
            p["ngay"] = _lam_sach_moc(p["ngay"], ("thu", "so_ngay", "ngay", "thang"))
        if "ky" in p and p["ky"] not in KY_HOP_LE:
            p["ky"] = "hom_nay"
        if "hoi" in p and p["hoi"] not in HOI_VAY_HOP_LE:
            p["hoi"] = "ky_tra_toi"
        for k in ("nguoi_nhan", "viec", "cau_hoi"):
            if k in p and p[k] is not None and not isinstance(p[k], str):
                p[k] = str(p[k])
        out.append(dict(y, tham_so=p))
    return out or [{"loai": "khong_ro", "tham_so": {}}]


def trang_thai_moi():
    return dict(xac_thuc_app_den=None, xac_thuc_30_ngay=True, nhac=[], nhac_cho=None, cau_cho_xac_thuc=None,
                dang_gap_nv=False, khong_nhac_goi_y=False, so_goi_y_thang={}, phieu=[])


class TroLy:
    def __init__(self, giao_dich, mo_hinh_cum, bo_loc, kho, ai=None):
        self.gd = giao_dich
        self.cum = mo_hinh_cum
        self.bo_loc = bo_loc
        self.kho = kho
        self.ai = ai

    # ------------------------------------------------------------------
    def loi_chao(self, ma):
        h = HO_MAU[ma]
        ten = h["ten"].split()[-1]
        return CHAO.format(goi=h["goi"], Goi=viet_hoa(h["goi"]), ten=ten)

    def xu_ly(self, cau: str, ma: str, now: datetime, tt: dict, dung_ai=True, vet_truoc=None):
        t0 = time.time()
        h = HO_MAU[ma]
        g, G = h["goi"], viet_hoa(h["goi"])
        vet = list(vet_truoc or [])
        nut = []

        if tt["dang_gap_nv"]:
            return self._kq("_(Trợ lý đang tạm dừng vì {g} đang trao đổi với nhân viên. Bấm “Kết thúc trao đổi với nhân viên” để quay lại trợ lý.)_".format(g=g),
                            [dict(id="ket_thuc_nv", nhan="Kết thúc trao đổi với nhân viên (mô phỏng)")], vet, t0, [])

        # (2) Bộ lọc đầu vào
        loc = self.bo_loc.xet(cau)
        vet.append(("2. Bộ lọc đầu vào (quy tắc + TF-IDF/hồi quy logistic, chạy độc lập với mô hình ngôn ngữ)",
                    dict(ket_qua=loc["ket_qua"], ly_do=loc["ly_do"], xac_suat={k: float(v) for k, v in loc["xac_suat"].items()})))
        if loc["ket_qua"] in ("chuyen_tien", "bao_mat"):
            y_dinh = [{"loai": loc["ket_qua"], "tham_so": {}}]
            vet.append(("3. Mô hình ngôn ngữ", "Không gọi — câu đã bị chặn ở bộ lọc, trả lời theo mẫu."))
            return self._tra_loi(y_dinh, ma, now, tt, vet, t0, cau, nguon_yd="bộ lọc")

        # (3) Che định danh + hiểu ý định
        t_ai = time.time()
        kq, nguon_yd, da_che, bang, loi = self.hieu_y_dinh(cau, loc, dung_ai)
        vet.append(("3a. Che tên người, số tài khoản trước khi gửi mô hình", dict(cau_gui_di=da_che, ma_tam=list(bang.keys()))))
        if loi:
            vet.append(("3b. Mô hình ngôn ngữ", f"Lỗi/hết lượt gọi → chuyển sang bộ hiểu ý định dự phòng. ({loi})"))
        vet.append((f"3b. Hiểu ý định – {nguon_yd} ({int((time.time() - t_ai) * 1000)} ms)", kq))
        # Câu nối tiếp chỉ nêu mốc thời gian ("tao hỏi là hôm trước", "còn tuần trước?") sau câu hỏi tổng kết
        # hoặc hỏi tiền vào → hiểu là hỏi lại câu đó cho mốc mới. Cả Gemini lẫn bộ dự phòng đều chỉ nhìn từng câu riêng lẻ nên cần bước này.
        truoc = tt.get("y_dinh_truoc") if isinstance(tt.get("y_dinh_truoc"), dict) else {}
        if (kq.get("do_tin_cay", 1) < 0.5 or kq["y_dinh"][0]["loai"] == "khong_ro") and truoc.get("loai") in ("tong_ket", "tra_tien_vao"):
            t_bd = bo_dau(cau)
            moi = None
            if truoc["loai"] == "tong_ket" and doc_ky_ro(t_bd):
                moi = {"loai": "tong_ket", "tham_so": {"ky": doc_ky_ro(t_bd), "hoi_thue": False}}
            elif truoc["loai"] == "tra_tien_vao" and doc_khung(t_bd):
                moi = {"loai": "tra_tien_vao", "tham_so": {"so_tien": (truoc.get("tham_so") or {}).get("so_tien"),
                                                           "khung": doc_khung(t_bd)}}
            if moi:
                kq = dict(kq, y_dinh=[moi], do_tin_cay=0.7, hoi_lai=None)
                nguon_yd += " + ngữ cảnh câu trước"
                vet.append(("3c. Ghép ngữ cảnh", dict(ly_do=f"câu trước hỏi {truoc['loai']}, câu này chỉ nêu mốc thời gian",
                                                      y_dinh=moi)))
        if kq.get("do_tin_cay", 1) < 0.5 or kq["y_dinh"][0]["loai"] == "khong_ro":
            hoi = kq.get("hoi_lai") if isinstance(kq.get("hoi_lai"), str) and kq.get("hoi_lai") else None
            hoi = hoi or f"Dạ em chưa nghe rõ ý {g}. {G} nói lại giúp em, ví dụ: “sáng giờ bán được nhiêu”, “khoản 150 ngàn vô chưa”, “thứ Sáu nhắc trả mối rau 3 triệu” nha."
            return self._kq(hoi, [], vet, t0, kq["y_dinh"], nguon_yd)
        try:
            return self._tra_loi(kq["y_dinh"], ma, now, tt, list(vet), t0, cau, nguon_yd=nguon_yd)
        except Exception as e:  # noqa: BLE001 – không để ứng dụng báo lỗi đỏ trước mặt khách
            vet.append(("4. Lỗi khi gọi hàm", f"{type(e).__name__}: {str(e)[:100]} → thử lại bằng bộ hiểu ý định dự phòng."))
            try:
                kq2 = phan_tich(cau)
                if kq2["y_dinh"][0]["loai"] != "khong_ro":
                    return self._tra_loi(lam_sach_y_dinh(kq2["y_dinh"]), ma, now, tt, vet, t0, cau,
                                         nguon_yd="bộ dự phòng (sau lỗi)")
            except Exception as e2:  # noqa: BLE001
                vet.append(("4. Bộ dự phòng cũng lỗi", f"{type(e2).__name__}: {str(e2)[:100]}"))
            return self._kq(f"Dạ em chưa xử lý được câu này. {G} nói lại cách khác giúp em, hoặc em chuyển nhân viên hỗ trợ {g} nha.",
                            [], vet, t0, kq["y_dinh"], nguon_yd)

    def hieu_y_dinh(self, cau, loc, dung_ai=True, cho_toi_da=8.0):
        """Bước 3, dùng chung cho khung chat và trang đo kiểm. Trả (kết quả, nguồn, câu đã che, bảng mã, lỗi)."""
        da_che, bang = an_toan.che_dinh_danh(cau)
        kq, nguon, loi = None, "Gemini", ""
        if self.ai and dung_ai:
            try:
                kq = self.ai.hieu_y_dinh(da_che, cho_toi_da=cho_toi_da)
                if kq.get("tu_bo_nho"):
                    nguon = "Gemini (bộ nhớ đệm)"
            except Exception as e:  # noqa: BLE001
                loi = str(e)[:120]
        if kq is None:
            kq = phan_tich(cau)
            nguon = "bộ dự phòng (quy tắc)"
        try:
            dtc = float(kq.get("do_tin_cay", 1))
        except (TypeError, ValueError):
            dtc = 0.5
        kq = dict(kq, do_tin_cay=dtc, y_dinh=lam_sach_y_dinh(an_toan.tra_lai_dinh_danh(kq.get("y_dinh"), bang)))
        if loc["ket_qua"] == "ngoai_pham_vi" and all(y["loai"] in ("khong_ro", "ngoai_pham_vi") for y in kq["y_dinh"]):
            kq["y_dinh"] = [{"loai": "ngoai_pham_vi", "tham_so": {}}]
        return kq, nguon, da_che, bang, loi

    # ------------------------------------------------------------------
    def _tra_loi(self, ds_y_dinh, ma, now, tt, vet, t0, cau, nguon_yd):
        tt["y_dinh_truoc"] = dict(ds_y_dinh[0]) if ds_y_dinh else None  # để hiểu câu hỏi nối tiếp
        h = HO_MAU[ma]
        g, G = h["goi"], viet_hoa(h["goi"])
        gd = self.gd[self.gd["ho"] == ma]
        doan, nut, ket_qua_ham, nguon_them = [], [], [], []

        # tầng 3: hỏi khoản vay khi chưa xác thực -> giữ câu hỏi, nhắn mở app
        can_t3 = any(y["loai"] == "khoan_vay" for y in ds_y_dinh)
        con_hieu_luc = tt["xac_thuc_app_den"] and tt["xac_thuc_app_den"] > now
        if can_t3 and not con_hieu_luc:
            tt["cau_cho_xac_thuc"] = dict(y_dinh=ds_y_dinh, cau=cau)
            vet.append(("4. Phân tầng dữ liệu", "Tầng 3 (khoản vay) cần xác thực tách kênh: ngân hàng đẩy thông báo vào app, khách xác thực sinh trắc trong app. Trợ lý KHÔNG gửi link hay nút dẫn ra ngoài."))
            txt = (f"Thông tin khoản vay cần {g} xác nhận trong app cho an toàn. {G} tự mở **app Ngân hàng Demo** trên điện thoại, "
                   f"em đã gửi sẵn một thông báo chờ xác nhận ở đó. Xác thực vân tay/khuôn mặt xong là em trả lời liền.")
            return self._kq(txt, [dict(id="xac_thuc_app", nhan="✅ Đã xác thực trên app (mô phỏng)")], vet, t0, ds_y_dinh, nguon_yd)

        for y in ds_y_dinh:
            loai, p = y["loai"], y.get("tham_so") or {}
            if loai == "tra_tien_vao":
                r = nv.tra_tien_vao(gd, now, p.get("so_tien"), p.get("khung"))
                ket_qua_ham.append(("tra_tien_vao", dict(so_tien=p.get("so_tien"), khung=p.get("khung")), r))
                doan.append(self._m_tien_vao(r, g, G))
            elif loai == "tong_ket":
                ky = p.get("ky") or "hom_nay"
                r = nv.tong_ket(gd, now, ky)
                ket_qua_ham.append(("tong_ket", dict(ky=ky), r))
                if r["tang"] == 2 and not tt["xac_thuc_30_ngay"]:
                    doan.append(f"Tổng {r['mo_ta']} là thông tin tầng 2: {g} cần xác thực lại trong app (lần gần nhất đã quá 30 ngày). {G} mở app Ngân hàng Demo xác thực xong hỏi lại em nha.")
                else:
                    doan.append(self._m_tong_ket(r, g, G, bool(p.get("hoi_thue"))))
            elif loai == "khoan_vay":
                hoi = p.get("hoi") or "ky_tra_toi"
                r = nv.thong_tin_vay(ma, now.date(), hoi, p.get("so_ngay_tre"))
                ket_qua_ham.append(("thong_tin_vay", dict(hoi=hoi, so_ngay_tre=p.get("so_ngay_tre")), r))
                if r.get("lai_suat"):
                    nguon_them.append(f"{r['lai_suat'] * 100:.1f}".replace(".", ","))
                if r.get("tra_truoc"):
                    nguon_them.append(f"{r['tra_truoc']['ty_le'] * 100:.1f}".replace(".", ","))
                txt, n2 = self._m_vay(r, g, G)
                doan.append(txt)
                nut += n2
            elif loai == "dieu_khoan_phi":
                txt = self._m_dieu_khoan(p.get("cau_hoi") or cau, g, vet, nguon_them)
                doan.append(txt)
            elif loai == "dat_nhac":
                d, mo_ta = nv.giai_ngay(p.get("ngay"), now.date())
                ket_qua_ham.append(("giai_ngay (quy đổi Âm–Dương lịch nếu cần)", dict(ngay=p.get("ngay")), dict(ngay=str(d) if d else None, mo_ta=mo_ta)))
                if not d:
                    doan.append(f"Dạ {g} muốn em nhắc vào ngày nào ạ? (Ví dụ: thứ Sáu, ngày mai, mùng 1, 23 tháng Chạp…)")
                else:
                    nhac = dict(id=uuid.uuid4().hex[:8], ngay=d, mo_ta_ngay=mo_ta, so_tien=p.get("so_tien"),
                                nguoi_nhan=p.get("nguoi_nhan"), viec=p.get("viec") or "việc đã hẹn")
                    tt["nhac_cho"] = nhac
                    doan.append(self._m_nhac_doc_lai(nhac, g, G))
                    nut += [dict(id="xac_nhan_nhac", nhan="✅ Xác nhận"), dict(id="sua_nhac", nhan="✏️ Sửa"),
                            dict(id="huy_nhac_cho", nhan="✖️ Hủy")]
            elif loai == "xem_nhac":
                ket_qua_ham.append(("danh_sach_nhac", {}, [dict(ngay=str(n["ngay"]), so_tien=n.get("so_tien")) for n in tt["nhac"]]))
                doan.append(self._m_ds_nhac(tt, g, G))
            elif loai == "huy_nhac":
                if tt["nhac_cho"]:
                    tt["nhac_cho"] = None
                    doan.append("Dạ em đã bỏ lời nhắc vừa ghi.")
                elif tt["nhac"]:
                    n = tt["nhac"].pop()
                    doan.append(f"Dạ em đã hủy lời nhắc “{n['viec']}” vào {n['mo_ta_ngay']}.")
                else:
                    doan.append(f"Hiện {g} chưa có lời nhắc nào để hủy.")
            elif loai == "hen_can_bo":
                doan.append(self.hen_can_bo(ma, now, tt))
            elif loai == "vi_sao_goi_y":
                doan.append(self.vi_sao(ma))
            elif loai == "chuyen_tien":
                doan.append(f"Dạ, em **không chuyển tiền được trong Zalo** để giữ an toàn cho {g}. {G} mở **app Ngân hàng Demo** để chuyển nhé. "
                            f"Nếu cần, em đặt lời nhắc chuyển khoản giúp {g} (ví dụ: “thứ Sáu nhắc trả mối rau 3 triệu”).")
            elif loai == "bao_mat":
                doan.append(f"⚠️ Ngân hàng Demo **không bao giờ** hỏi mật khẩu, mã OTP hay mã xác thực, kể cả qua Zalo. Ai hỏi những thông tin này là lừa đảo — {g} đừng cung cấp nha.")
            elif loai == "han_muc_vay":
                doan.append(f"Dạ, hạn mức vay phải do cán bộ tín dụng thẩm định nên em không ước tính và không hứa được duyệt. {G} muốn em hẹn cán bộ tín dụng gọi tư vấn không ạ?")
                nut.append(dict(id="hen_can_bo", nhan="📅 Hẹn cán bộ tín dụng"))
            elif loai == "tu_van_thue":
                doan.append(f"Dạ em không tư vấn thuế. {G} xem và khai thuế trên ứng dụng **eTax Mobile** của cơ quan thuế, hoặc hỏi cơ quan thuế nơi kinh doanh. Em có thể cho {g} xem tổng tiền vào tài khoản để tham khảo.")
            elif loai in ("gap_nhan_vien", "ngoai_pham_vi"):
                txt, n2 = self.chuyen_nhan_vien(ma, now, tt, loai == "ngoai_pham_vi")
                doan.append(txt)
                nut += n2
            elif loai == "chao_hoi":
                if re.search(r"cam on|thank|cam ou", bo_dau(cau)):
                    doan.append(f"Dạ không có chi ạ! {G} cần gì cứ nhắn em nha.")
                else:
                    doan.append(f"Dạ em đây! {G} cần xem tiền vào, tổng kết, khoản vay hay đặt lời nhắc ạ?")
        for ten, tham_so, r in ket_qua_ham:
            vet.append((f"4. Hàm CHỈ ĐỌC: {ten}", dict(tham_so=tham_so, ket_qua=r)))
        txt = "\n\n".join(x for x in doan if x)
        return self._kq(txt, nut, vet, t0, ds_y_dinh, nguon_yd, ket_qua_ham, nguon_them)

    def _kq(self, txt, nut, vet, t0, y_dinh, nguon_yd="", ket_qua_ham=None, nguon_them=None):
        txt, co_link = an_toan.loai_link(txt)
        nguon = json.dumps([r for _, _, r in (ket_qua_ham or [])], default=str, ensure_ascii=False)
        nguon += " " + " ".join(nv.tien(x) for x in _cac_so_nguyen(ket_qua_ham))
        nguon += " " + " ".join(nv.tien_lam_tron(x) for x in _cac_so_nguyen(ket_qua_ham))
        nguon += " " + " ".join(nguon_them or [])
        nguon += " 150% 10%/năm 10 ngày 30 ngày 4.1 4.3 5.1 6.1 6.2 6.3 6.4 7.2 1 2 3 4 5 6 17 7:30 8 12 1,2 0,5 6 tuần"
        dung, la = an_toan.kiem_tra_so(_bo_markdown(txt), nguon + " " + json.dumps(y_dinh, ensure_ascii=False))
        vet.append(("5. Ghép câu trả lời theo mẫu cố định + kiểm tra tự động",
                    dict(khong_chua_link=not co_link, so_lieu_khop_nguon=dung, so_la=la)))
        return dict(tra_loi=txt, nut=nut, vet=vet, y_dinh=y_dinh, nguon_y_dinh=nguon_yd,
                    thoi_gian_ms=int((time.time() - t0) * 1000))

    # ---------------- các mẫu câu trả lời ----------------
    def _m_tien_vao(self, r, g, G):
        if r["so_tien"]:
            st = nv.tien(r["so_tien"])
            if r["so_khop"] == 0:
                s = f"**Chưa có** {g} ơi. Trong {r['mo_ta']} chưa có khoản {st} nào vào."
                if r["gan_nhat"]:
                    s += f" Khoản gần nhất là **{nv.tien(r['gan_nhat']['so_tien'])} lúc {r['gan_nhat']['gio']}**."
                s += f"\n\n_Em tra theo số tiền và giờ, không theo tên (khách có thể chuyển bằng tài khoản người nhà). Nếu khách đưa bill mà chưa thấy tiền, {g} cẩn thận bill giả nha._"
                return s
            ds = "; ".join(f"lúc {k['gio']} từ {k['nguoi']}" for k in r["cac_khoan"])
            return f"**Có rồi** {g}: {r['so_khop']} khoản {st} vào trong {r['mo_ta']} — {ds}."
        if r["so_khop"] == 0:
            s = f"Trong {r['mo_ta']} chưa có khoản tiền vào nào."
            if r["gan_nhat"]:
                s += f" Khoản gần nhất là {nv.tien(r['gan_nhat']['so_tien'])} lúc {r['gan_nhat']['gio']}."
            return s
        ds = "\n".join(f"- {k['gio']}: **{nv.tien(k['so_tien'])}** – {k['nguoi']}" for k in r["cac_khoan"][:5])
        return f"Trong {r['mo_ta']} có **{r['so_khop']} khoản** tiền vào, tổng **{nv.tien(r['tong_khop'])}**. Mấy khoản gần nhất:\n{ds}"

    def _m_tong_ket(self, r, g, G, hoi_thue):
        tien = nv.tien if r["tang"] == 1 else nv.tien_lam_tron
        s = f"{viet_hoa(r['mo_ta'])} {g} có **{nv.so(r['so_khoan'])} khoản** tiền vào, tổng **{tien(r['tong'])}**"
        if r["chenh_pt"] is not None:
            xu = "tăng" if r["chenh_pt"] >= 0 else "giảm"
            s += f", {xu} {abs(r['chenh_pt'])}% so với {r['mo_ta_ss']} ({tien(r['tong_ss'])})"
        s += "."
        if r["gio_dong"] is not None and r["tang"] == 1:
            s += f" Đông khách nhất khoảng {r['gio_dong']}–{r['gio_dong'] + 1} giờ."
        if r["so_khoan_loai_ra"]:
            s += f"\n\n_Em đã không tính {r['so_khoan_loai_ra']} khoản có mã nội bộ (giải ngân, tự chuyển cùng ngân hàng, hoàn tiền)._"
        if r["tang"] == 2:
            s += "\n\n_Số đã làm tròn; đây là tiền vào tài khoản kinh doanh để tham khảo, không phải doanh thu._"
        if hoi_thue:
            s += (f"\n\n📌 Về thuế: con số này **chỉ là tiền vào tài khoản tại Ngân hàng Demo**, chưa gồm tiền mặt và tài khoản khác, "
                  f"nên chưa phải doanh thu tính thuế. Em không so với ngưỡng thuế và không tư vấn thuế; {g} kiểm tra trên ứng dụng **eTax Mobile** của cơ quan thuế nha.")
        return s

    def _m_vay(self, r, g, G):
        if not r.get("co_vay"):
            return f"Hiện {g} chưa có khoản vay nào tại Ngân hàng Demo.", []
        nut = []
        k = r.get("ky_toi")
        hoi = r["hoi"]
        if hoi == "ky_tra_toi" and k:
            s = (f"Kỳ tới {g} trả vào **{nv.ngay(k['han'])}** (còn {k['con_ngay']} ngày): gốc {nv.tien(k['goc'])} + lãi {nv.tien(k['lai'])} "
                 f"= **{nv.tien(k['tong'])}**.")
            if k["doi_ngay"]:
                s += " Ngày trả rơi vào Chủ nhật nên được dời sang ngày làm việc kế tiếp, không tính lãi chậm trả (Điều 4.3)."
            s += f" _(Hợp đồng {r['so_hd']}, theo lịch trả nợ – Điều 4.1)_"
            return s, nut
        if hoi == "du_no":
            return f"Dư nợ gốc hiện tại của {g} là **{nv.tien(r['du_no'])}**, còn {r['so_ky_con']} kỳ trả. _(Hợp đồng {r['so_hd']})_", nut
        if hoi == "lai_suat":
            ls = f"{r['lai_suat'] * 100:.1f}".replace(".", ",").replace(",0", "")
            return f"Lãi suất khoản vay của {g} là **{ls}%/năm**, tính trên dư nợ gốc thực tế và số ngày thực tế (Điều 4.1).", nut
        if hoi == "tre_han" and r.get("tre"):
            t = r["tre"]
            mo = f"Ví dụ nếu kỳ này trả trễ {t['so_ngay']} ngày" if t["mac_dinh"] else f"Nếu kỳ này trả trễ {t['so_ngay']} ngày"
            s = (f"{mo}: lãi chậm trả trên gốc quá hạn khoảng **{nv.tien(t['phat_goc'])}** (150% lãi suất – Điều 6.2) và trên tiền lãi khoảng "
                 f"**{nv.tien(t['phat_lai'])}** (10%/năm – Điều 6.3), cộng khoảng **{nv.tien(t['tong_phat'])}**.")
            if t["anh_huong_cic"]:
                s += " ⚠️ Trễ **từ 10 ngày trở lên** còn có thể bị chuyển nhóm nợ, ảnh hưởng các lần vay sau (Điều 6.4)."
            s += f" Nếu đang kẹt tiền, {g} có thể đề nghị điều chỉnh kỳ hạn **trước ngày đến hạn** (Điều 7.2) — em hẹn cán bộ tín dụng gọi {g} nhé?"
            nut.append(dict(id="hen_can_bo", nhan="📅 Hẹn cán bộ tín dụng"))
            return s, nut
        if hoi == "tra_truoc_han" and r.get("tra_truoc"):
            t = r["tra_truoc"]
            tl = f"{t['ty_le'] * 100:.1f}".replace(".", ",").replace(",0", "")
            if t["ty_le"] == 0:
                return f"Khoản vay đang ở tháng thứ {t['thang_thu']}, trả trước hạn **miễn phí** (Biểu phí Mục 1, Hợp đồng Điều 5.1).", nut
            return f"Khoản vay đang ở tháng thứ {t['thang_thu']}, phí trả trước hạn là **{tl}% số tiền trả trước** (Biểu phí Mục 1, Hợp đồng Điều 5.1).", nut
        return f"Dạ em chưa có thông tin đó về khoản vay của {g}.", nut

    def _m_dieu_khoan(self, cau_hoi, g, vet, nguon_them=None):
        ds = self.kho.tim(cau_hoi, k=3)
        if nguon_them is not None:  # điều khoản được trích là nguồn hợp lệ cho bước kiểm tra số liệu
            nguon_them += [d["ma"] + " " + d["noi_dung"] for d in ds]
        vet.append(("4. Truy xuất có dẫn nguồn (RAG) trên hợp đồng mẫu + biểu phí", [dict(ma=d["ma"], diem=round(d["diem"], 2)) for d in ds]))
        if not ds:
            return f"Dạ em chưa tìm thấy điều khoản phù hợp. Em chuyển câu hỏi cho nhân viên giúp {g} nhé."
        if self.ai:
            try:
                txt = self.ai.dien_giai(cau_hoi, ds, g)
                dung, la = an_toan.kiem_tra_so(txt, " ".join(d["ma"] + " " + d["noi_dung"] for d in ds))
                vet.append(("4b. Mô hình diễn đạt điều khoản + kiểm tra số", dict(so_khop_dieu_khoan=dung, so_la=la)))
                if dung:
                    return txt
            except Exception as e:  # noqa: BLE001
                vet.append(("4b. Mô hình diễn đạt điều khoản", f"Không gọi được ({str(e)[:80]}) → trích nguyên văn điều khoản."))
        d = ds[0]
        nguon = "Biểu phí" if "Biểu phí" in d["nguon"] else "Hợp đồng mẫu"
        return f"Theo **{nguon} – {d['ma']} ({d['tieu_de']})**: {d['noi_dung']}"

    def _m_nhac_doc_lai(self, n, g, G):
        s = f"Em đọc lại nha: nhắc {g} **{n['viec']}**"
        if n.get("so_tien"):
            s += f", số tiền **{nv.tien(n['so_tien'])}**"
        if n.get("nguoi_nhan"):
            s += f", người nhận **{n['nguoi_nhan']}**"
        s += f", vào **{n['mo_ta_ngay']}**. {G} bấm **Xác nhận** nếu đúng nhé."
        s += f"\n\n_Đến ngày em sẽ nhắc và hướng dẫn {g} mở app để chuyển — em không chuyển tiền trong Zalo._"
        return s

    def _m_ds_nhac(self, tt, g, G):
        if not tt["nhac"]:
            return f"Hiện {g} chưa có lời nhắc nào."
        dong = []
        for n in sorted(tt["nhac"], key=lambda x: x["ngay"]):
            s = f"- {n['mo_ta_ngay']}: {n['viec']}"
            if n.get("so_tien"):
                s += f" – {nv.tien(n['so_tien'])}"
            dong.append(s)
        return f"{G} đang có {len(dong)} lời nhắc:\n" + "\n".join(dong)

    # ---------------- các hành động từ nút bấm ----------------
    def xac_nhan_nhac(self, ma, tt):
        g = HO_MAU[ma]["goi"]
        n = tt.get("nhac_cho")
        if not n:
            return "Lời nhắc này đã được xử lý rồi ạ."
        tt["nhac"].append(n)
        tt["nhac_cho"] = None
        return f"✅ Em đã lưu lời nhắc vào {n['mo_ta_ngay']}. Đến ngày em sẽ nhắn {g}."

    def xac_thuc_xong(self, ma, now, tt):
        tt["xac_thuc_app_den"] = now + timedelta(minutes=PHUT_XAC_THUC)
        cho = tt.get("cau_cho_xac_thuc")
        tt["cau_cho_xac_thuc"] = None
        vet = [("Xác thực tách kênh (mô phỏng)", f"Khách đã xác thực sinh trắc trong app. Trợ lý được trả lời thông tin tầng 3 trong {PHUT_XAC_THUC} phút; tin trả lời che số hợp đồng.")]
        if not cho:
            return dict(tra_loi="Dạ em đã nhận xác thực. Mời hỏi em về khoản vay nha.", nut=[], vet=vet, y_dinh=[], nguon_y_dinh="", thoi_gian_ms=0)
        return self._tra_loi(cho["y_dinh"], ma, now, tt, vet, time.time(), cho["cau"], nguon_yd="(câu hỏi đã giữ chờ xác thực)")

    def hen_can_bo(self, ma, now, tt):
        g = HO_MAU[ma]["goi"]
        if trong_gio_lam_viec(now) and now.hour < 16:
            khi = "trong hôm nay"
        else:
            khi = f"vào sáng {nv.ngay(ngay_lam_viec_ke(now))}"
        tt["phieu"].append(dict(loai="hen_can_bo_tin_dung", luc=now, khi=khi))
        return (f"📅 Em đã gửi yêu cầu hẹn. Cán bộ tín dụng phụ trách sẽ gọi {g} {khi} để tư vấn. "
                f"Cán bộ sẽ không bao giờ hỏi mật khẩu hay mã OTP của {g}.")

    def chuyen_nhan_vien(self, ma, now, tt, ngoai_pham_vi=False):
        g = HO_MAU[ma]["goi"]
        mo = "Câu này nằm ngoài phạm vi của em. " if ngoai_pham_vi else ""
        if trong_gio_lam_viec(now):
            tt["dang_gap_nv"] = True
            return (mo + f"Em chuyển {g} sang **nhân viên chăm sóc khách hàng**; trong lúc nhân viên trả lời, em tạm dừng.",
                    [dict(id="ket_thuc_nv", nhan="Kết thúc trao đổi với nhân viên (mô phỏng)")])
        tt["phieu"].append(dict(loai="goi_lai", luc=now))
        return (mo + f"Bây giờ ngoài giờ làm việc, em đã tạo **phiếu hẹn gọi lại**: nhân viên sẽ gọi {g} khoảng 8 giờ sáng {nv.ngay(ngay_lam_viec_ke(now))}.", [])

    # ---------------- gợi ý đúng lúc ----------------
    def goi_y_chu_dong(self, ma, now, tt):
        if tt["khong_nhac_goi_y"]:
            return None
        thang = now.strftime("%Y-%m")
        if tt["so_goi_y_thang"].get(thang, 0) >= 2:
            return None
        gy = self.cum.goi_y(ma, now.date())
        if not gy:
            return None
        tt["so_goi_y_thang"][thang] = tt["so_goi_y_thang"].get(thang, 0) + 1
        h = HO_MAU[ma]
        g, ten = h["goi"], h["ten"].split()[-1]
        nghe = {"Sạp vải": "các sạp vải", "Quán bún": "các quán ăn", "Tạp hóa": "các tiệm tạp hóa"}[h["nghe"]]
        if gy["loai"] == "truoc_tet":
            txt = (f"💡 {viet_hoa(g)} {ten} ơi, {nghe} có nhịp bán giống {g} thường có tiền vào **tháng {gy['thang']} cao hơn khoảng {gy['tang']}%** "
                   f"so với trung bình năm, và nhiều chủ sạp nhập thêm hàng trong khoảng 6 tuần trước Tết. Còn **{gy['con_ngay']} ngày** nữa là Tết. "
                   f"Nếu {g} cần tư vấn vốn nhập hàng, em hẹn cán bộ tín dụng gọi {g} nhé?")
        else:
            txt = (f"💡 {viet_hoa(g)} {ten} ơi, {nghe} có nhịp bán giống {g} thường có tiền vào **tháng {gy['thang']} cao hơn khoảng {gy['tang']}%** so với trung bình năm. "
                   f"Nếu {g} cần chuẩn bị vốn hàng, em hẹn cán bộ tín dụng gọi {g} nhé?")
        vet = [("Gợi ý đúng lúc (học máy phân cụm K-means)", dict(cum=gy["thong_tin"]["ten_cum"], xep_bang=gy["thong_tin"]["xep_bang"],
                                                             loai=gy["loai"], tang_phan_tram=gy["tang"], gioi_han="tối đa 2 lần/tháng, có nút Không nhắc nữa"))]
        return dict(tra_loi=txt, vet=vet, y_dinh=[], nguon_y_dinh="", thoi_gian_ms=0,
                    nut=[dict(id="hen_can_bo", nhan="📅 Hẹn cán bộ tín dụng"), dict(id="vi_sao", nhan="❓ Vì sao?"),
                         dict(id="khong_nhac", nhan="🔕 Không nhắc nữa")])

    def vi_sao(self, ma):
        tt = self.cum.thong_tin_ho(ma)
        g = HO_MAU[ma]["goi"]
        nhip = self.cum.nhip_cum[tt["cum"]]
        cao = int(nhip.idxmax())
        so = lambda x: f"{x:.2f}".replace(".", ",")  # noqa: E731
        s = (f"Em xếp {g} vào nhóm **“{tt['ten_cum']}”** ({tt['so_ho_cum']} hộ). ")
        if tt["xep_bang"].startswith("3"):
            s += f"{viet_hoa(g)} mới có {tt['so_thang']} tháng dữ liệu nên em dùng 3 đặc trưng đầu: "
        else:
            s += "Em dùng 4 đặc trưng dòng tiền: "
        s += (f"mỗi khoản tiền vào trung bình {nv.tien(round(tt['gia_tb'], -3))} (nhóm: {nv.tien(round(tt['cum_gia_tb'], -3))}), "
              f"{tt['so_khoan_ngay']:.0f} khoản mỗi ngày (nhóm: {tt['cum_so_khoan']:.0f}), tỷ lệ tiền vào cuối tuần so với ngày thường {so(tt['ty_le_cuoi_tuan'])} (nhóm: {so(tt['cum_cuoi_tuan'])}). "
              f"Nhóm này có tiền vào cao nhất vào tháng {cao}, khoảng {round((nhip[cao] - 1) * 100)}% trên mức trung bình năm.\n\n"
              f"_Gợi ý chỉ để tham khảo, không dùng để chấm điểm tín dụng hay từ chối dịch vụ._")
        return s


def _cac_so_nguyen(ket_qua_ham):
    out = []

    def duyet(x):
        if isinstance(x, bool):
            return
        if isinstance(x, (int, float)):
            out.append(x)
        elif isinstance(x, dict):
            for v in x.values():
                duyet(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                duyet(v)
    for _, _, r in ket_qua_ham or []:
        duyet(r)
    return out


def _bo_markdown(s):
    return s.replace("*", "").replace("_", " ")
