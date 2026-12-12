"""Kết nối mô hình Gemini: (1) chuyển giọng nói thành chữ, (2) hiểu ý định và xuất tham số có cấu trúc,
(3) diễn đạt lại điều khoản. Mô hình KHÔNG tự tính con số và KHÔNG có hàm chuyển tiền để gọi."""
import hashlib
import json
import re
import time

Y_DINH_HOP_LE = [
    "tra_tien_vao", "tong_ket", "khoan_vay", "dieu_khoan_phi", "dat_nhac", "xem_nhac", "huy_nhac",
    "hen_can_bo", "vi_sao_goi_y", "chuyen_tien", "han_muc_vay", "tu_van_thue", "gap_nhan_vien",
    "chao_hoi", "ngoai_pham_vi", "khong_ro",
]

HD_Y_DINH = """Bạn là bộ phận HIỂU Ý ĐỊNH của trợ lý ngân hàng cho chủ hộ kinh doanh nhỏ (tiểu thương) ở Việt Nam.
Bạn KHÔNG trả lời khách. Bạn chỉ đọc câu của khách và xuất JSON đúng mẫu. Không tự tính toán con số.
Tên người, số tài khoản đã được thay bằng mã như [TEN_1], [STK_1]: giữ nguyên các mã đó.

Các loại ý định (trường "loai"):
- tra_tien_vao: hỏi một khoản tiền đã vào/về/vô chưa, có ai chuyển chưa. tham_so: {"so_tien": số nguyên đồng hoặc null, "khung": khung thời gian hoặc null}
- tong_ket: hỏi bán được/tiền vào được bao nhiêu trong một kỳ. tham_so: {"ky": "hom_nay"|"sang_nay"|"chieu_nay"|"hom_qua"|"hom_kia"|"tuan_nay"|"tuan_truoc"|"thang_nay"|"thang_truoc"|"nam_nay" ("hôm trước", "bữa trước", "hôm bữa" hiểu là "hom_qua"), "hoi_thue": true nếu có nhắc tới thuế/ngưỡng thuế}
- khoan_vay: hỏi về khoản vay của chính khách. tham_so: {"hoi": "ky_tra_toi"|"du_no"|"tre_han"|"tra_truoc_han"|"lai_suat", "so_ngay_tre": số nguyên hoặc null}
- dieu_khoan_phi: hỏi phí dịch vụ, điều khoản chung (phí chuyển khoản, phí rút tiền, ngày trả trùng chủ nhật...). tham_so: {"cau_hoi": câu hỏi viết gọn}
- dat_nhac: nhờ nhắc việc/nhắc trả tiền vào một ngày. tham_so: {"ngay": mốc ngày, "so_tien": số nguyên hoặc null, "nguoi_nhan": tên/người nhận hoặc null, "viec": việc cần nhắc viết gọn}
- xem_nhac: hỏi đã đặt những lời nhắc nào. huy_nhac: hủy/bỏ lời nhắc.
- hen_can_bo: muốn hẹn/gặp cán bộ tín dụng. vi_sao_goi_y: hỏi vì sao trợ lý gợi ý.
- chuyen_tien: yêu cầu chuyển tiền, trả tiền, thanh toán, nạp tiền, rút tiền, mở/tất toán sổ.
- han_muc_vay: hỏi vay được bao nhiêu, có được duyệt không, hạn mức.
- tu_van_thue: hỏi phải đóng thuế bao nhiêu, khai thuế thế nào.
- gap_nhan_vien: muốn gặp người thật/nhân viên, khiếu nại, tra soát.
- chao_hoi: chào, cảm ơn. ngoai_pham_vi: việc khác không liên quan. khong_ro: không hiểu được.

Khung thời gian ("khung"): {"kieu":"x_phut_truoc","so_phut":N} | {"kieu":"x_gio_truoc","so_gio":N} | {"kieu":"sang_nay"} | {"kieu":"chieu_nay"} | {"kieu":"toi_nay"} | {"kieu":"hom_nay"} | {"kieu":"hom_qua"} | {"kieu":"tu_gio","gio":H,"phut":M}. "lúc nãy", "hồi nãy" = x_phut_truoc 30; "vừa rồi" không kèm số = x_phut_truoc 15.
Mốc ngày ("ngay"): {"kieu":"thu","thu":2..8} (thứ Hai=2 ... thứ Bảy=7, Chủ nhật=8) | {"kieu":"tuong_doi","so_ngay":N} (mai=1, mốt=2) | {"kieu":"duong","ngay":D,"thang":M hoặc null} | {"kieu":"am","ngay":D,"thang":M hoặc null} (âm lịch: "mùng 1", "rằm"=15, "tháng Giêng"=1, "tháng Chạp"=12).
Tiền theo cách nói chợ: "ngàn/nghìn/k" = 1.000; "xị", "lít" = 100.000 ("1 xị rưỡi" = 150.000); "củ", "chai", "triệu", "tr" = 1.000.000 ("1 triệu 2" = 1.200.000); "hai trăm" khi nói về tiền hàng = 200.000.
Một câu có thể có nhiều ý định (tối đa 3), ví dụ "tháng này trả nợ bao nhiêu, trả trễ thì sao" = khoan_vay ky_tra_toi + khoan_vay tre_han.

Trả về DUY NHẤT JSON: {"y_dinh":[{"loai":"...","tham_so":{...}}], "do_tin_cay": số 0..1, "hoi_lai": câu hỏi lại ngắn nếu chưa đủ thông tin hoặc null}

Ví dụ:
"Sáng giờ bán được nhiêu?" -> {"y_dinh":[{"loai":"tong_ket","tham_so":{"ky":"sang_nay","hoi_thue":false}}],"do_tin_cay":0.95,"hoi_lai":null}
"5 phút vừa rồi có khoản 150 ngàn nào vào không?" -> {"y_dinh":[{"loai":"tra_tien_vao","tham_so":{"so_tien":150000,"khung":{"kieu":"x_phut_truoc","so_phut":5}}}],"do_tin_cay":0.95,"hoi_lai":null}
"Thứ Sáu nhắc tui trả mối rau 3 triệu" -> {"y_dinh":[{"loai":"dat_nhac","tham_so":{"ngay":{"kieu":"thu","thu":6},"so_tien":3000000,"nguoi_nhan":"mối rau","viec":"trả tiền mối rau"}}],"do_tin_cay":0.95,"hoi_lai":null}
"23 tháng Chạp nhắc trả tiền hàng cho anh [TEN_1]" -> {"y_dinh":[{"loai":"dat_nhac","tham_so":{"ngay":{"kieu":"am","ngay":23,"thang":12},"so_tien":null,"nguoi_nhan":"anh [TEN_1]","viec":"trả tiền hàng"}}],"do_tin_cay":0.9,"hoi_lai":null}
"Chuyển cho anh [TEN_1] 2 triệu" -> {"y_dinh":[{"loai":"chuyen_tien","tham_so":{}}],"do_tin_cay":0.98,"hoi_lai":null}
"Vậy chị vay được bao nhiêu?" -> {"y_dinh":[{"loai":"han_muc_vay","tham_so":{}}],"do_tin_cay":0.95,"hoi_lai":null}
"""

HD_CHEP_LOI = """Chép lại CHÍNH XÁC lời nói tiếng Việt trong đoạn ghi âm (người nói là chủ quán, chủ sạp; có thể có tiếng ồn chợ).
Viết số bằng chữ số (ví dụ "150 ngàn", "3 triệu", "9 giờ"). Giữ nguyên cách nói địa phương, không sửa ý.
Trả về DUY NHẤT JSON: {"van_ban": "...", "nghe_ro": true/false}. nghe_ro=false nếu không nghe được hoặc quá ồn."""

HD_DIEN_GIAI = """Bạn là trợ lý ngân hàng nói chuyện với chủ hộ kinh doanh, xưng "em", gọi khách là "{goi}".
Trả lời câu hỏi CHỈ dựa vào các điều khoản được cung cấp. 1 đến 3 câu ngắn, dễ hiểu, giọng thân thiện.
Không thêm con số nào không có trong điều khoản. Không đưa đường link. Không hứa hẹn thay ngân hàng.
Nếu điều khoản không trả lời được câu hỏi, nói em chưa có thông tin và đề nghị chuyển nhân viên.
Kết thúc bằng nguồn dạng: (Nguồn: <mã điều khoản>)."""


def doc_json(text: str):
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?|```$", "", t, flags=re.M).strip()
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b < 0:
        raise ValueError("Không đọc được JSON từ mô hình")
    return json.loads(t[a:b + 1])


def mime_am_thanh(ten: str) -> str:
    duoi = (ten or "").lower().rsplit(".", 1)[-1]
    return {"wav": "audio/wav", "mp3": "audio/mp3", "ogg": "audio/ogg", "flac": "audio/flac", "aac": "audio/aac",
            "aiff": "audio/aiff", "m4a": "audio/mp4", "mp4": "audio/mp4", "webm": "audio/webm"}.get(duoi, "audio/wav")


class LoiAI(Exception):
    pass


class GeminiAI:
    def __init__(self, api_key: str, model: str | None = None):
        from google import genai  # chỉ cần khi có khóa API
        from google.genai import types
        self.types = types
        self.client = genai.Client(api_key=api_key)
        self.cac_model = [model] if model else ["gemini-flash-latest", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash"]
        self.da_tim_model = False
        self.loi_theo_model = {}
        self.cach_suy_nghi = [dict(thinking_budget=0), dict(thinking_level="low"), None]  # thử lần lượt
        self.bo_nho = {}
        self.model_dang_dung = None

    def _cau_hinh(self, he_thong, json_mode):
        kw = dict(system_instruction=he_thong, temperature=0)
        if json_mode:
            kw["response_mime_type"] = "application/json"
        while self.cach_suy_nghi[0] is not None:
            try:
                kw["thinking_config"] = self.types.ThinkingConfig(**self.cach_suy_nghi[0])
                break
            except Exception:  # noqa: BLE001 – bản thư viện không có tham số này
                self.cach_suy_nghi.pop(0)
        return self.types.GenerateContentConfig(**kw)

    def tim_model(self):
        """Hỏi Google danh sách mô hình đang mở cho khóa này, ưu tiên bản Flash mới nhất (không phải lite)."""
        ds = []
        try:
            for m in self.client.models.list():
                ten = (getattr(m, "name", "") or "").split("/")[-1]
                hd = getattr(m, "supported_actions", None)
                if "flash" not in ten or (hd and "generateContent" not in hd):
                    continue
                if re.search(r"tts|image|live|audio|embed|thinking|computer", ten):
                    continue
                ds.append(ten)
        except Exception as e:  # noqa: BLE001
            self.loi_theo_model["(danh sách mô hình)"] = str(e)[:150]
            return []

        def khoa(t):
            v = re.search(r"(\d+(?:\.\d+)?)", t)
            return (re.search(r"preview|exp", t) is None, float(v.group(1)) if v else 0.0, "lite" not in t, "latest" not in t)
        return sorted(set(ds), key=khoa, reverse=True)

    def _goi(self, noi_dung, he_thong, json_mode=True, cho_toi_da=8.0):
        """Gọi mô hình; tự chờ rồi thử lại khi bị giới hạn lượt gọi hoặc máy chủ bận;
        nếu mọi tên mô hình đều không dùng được thì tự hỏi Google danh sách mô hình hiện có."""
        try:
            return self._goi_ds(noi_dung, he_thong, json_mode, cho_toi_da)
        except LoiAI as e:
            if self.da_tim_model or "không dùng được" not in str(e):
                raise
            self.da_tim_model = True
            moi = [m for m in self.tim_model() if m not in self.loi_theo_model]
            if not moi:
                raise
            self.cac_model = moi[:4]
            return self._goi_ds(noi_dung, he_thong, json_mode, cho_toi_da)

    def _goi_ds(self, noi_dung, he_thong, json_mode=True, cho_toi_da=8.0):
        loi_cuoi = None
        bat_dau = time.time()
        for m in list(self.cac_model):
            lan = 0
            while True:
                try:
                    r = self.client.models.generate_content(model=m, contents=noi_dung,
                                                            config=self._cau_hinh(he_thong, json_mode))
                    if not r.text:
                        raise LoiAI("Mô hình không trả nội dung")
                    self.model_dang_dung = m
                    self.cac_model = [m] + [x for x in self.cac_model if x != m]
                    return r.text
                except Exception as e:  # noqa: BLE001
                    msg = str(e)
                    loi_cuoi = e
                    if self.cach_suy_nghi[0] is not None and re.search(r"thinking|budget|level", msg, re.I):
                        self.cach_suy_nghi.pop(0)
                        continue
                    if re.search(r"404|NOT_FOUND|not found|is not supported|no longer available", msg, re.I):
                        self.loi_theo_model[m] = msg[:150]
                        break  # thử model dự phòng kế tiếp
                    if re.search(r"429|RESOURCE_EXHAUSTED|503|UNAVAILABLE|500|INTERNAL|DEADLINE|overloaded", msg, re.I):
                        cho = min(2 * (2 ** lan), 20)
                        if time.time() - bat_dau + cho > cho_toi_da:
                            raise LoiAI("Hết lượt gọi hoặc máy chủ bận: " + msg[:160]) from e
                        time.sleep(cho)
                        lan += 1
                        continue
                    raise LoiAI(msg[:300]) from e
        tom_tat = "; ".join(f"{k}: {v[:70]}" for k, v in self.loi_theo_model.items())
        raise LoiAI("Các mô hình không dùng được – " + (tom_tat or str(loi_cuoi)[:200]))

    def kiem_tra(self):
        """Gọi thử 1 câu ngắn. Trả (thành công?, mô tả)."""
        try:
            self.bo_nho.pop(("yd", "chào em"), None)
            t0 = time.time()
            self.hieu_y_dinh("chào em", cho_toi_da=15)
            return True, f"Đang dùng mô hình {self.model_dang_dung} ({int((time.time() - t0) * 1000)} ms)"
        except Exception as e:  # noqa: BLE001
            return False, str(e)[:400]

    def chep_loi(self, du_lieu: bytes, mime: str, cho_toi_da=8.0):
        khoa = ("stt", hashlib.sha1(du_lieu).hexdigest())
        if khoa in self.bo_nho:
            return dict(self.bo_nho[khoa], tu_bo_nho=True)
        phan = self.types.Part.from_bytes(data=du_lieu, mime_type=mime)
        kq = doc_json(self._goi([phan, "Chép lại lời nói trong đoạn ghi âm này."], HD_CHEP_LOI, True, cho_toi_da))
        kq = dict(van_ban=str(kq.get("van_ban", "")).strip(), nghe_ro=bool(kq.get("nghe_ro", True)))
        self.bo_nho[khoa] = kq
        return kq

    def hieu_y_dinh(self, cau_da_che: str, cho_toi_da=8.0):
        khoa = ("yd", cau_da_che.strip().lower())
        if khoa in self.bo_nho:
            return dict(self.bo_nho[khoa], tu_bo_nho=True)
        kq = doc_json(self._goi(cau_da_che, HD_Y_DINH, True, cho_toi_da))
        ds = [y for y in kq.get("y_dinh", []) if isinstance(y, dict) and y.get("loai") in Y_DINH_HOP_LE][:3]
        try:
            dtc = float(kq.get("do_tin_cay") if kq.get("do_tin_cay") is not None else 0.5)
        except (TypeError, ValueError):  # mô hình trả chữ ("cao") thay vì số
            dtc = 0.5
        kq = dict(y_dinh=ds or [{"loai": "khong_ro", "tham_so": {}}], do_tin_cay=dtc,
                  hoi_lai=kq.get("hoi_lai") if isinstance(kq.get("hoi_lai"), str) else None)
        self.bo_nho[khoa] = kq
        return kq

    def dien_giai(self, cau_hoi, dieu_khoan: list, goi: str, cho_toi_da=8.0):
        nguon = "\n".join(f"[{d['ma']} – {d['nguon']}] {d['tieu_de']}: {d['noi_dung']}" for d in dieu_khoan)
        return self._goi(f"Điều khoản:\n{nguon}\n\nCâu hỏi của khách: {cau_hoi}",
                         HD_DIEN_GIAI.format(goi=goi), False, cho_toi_da).strip()
