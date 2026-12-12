"""Các hàm NGHIỆP VỤ CHỈ ĐỌC. Mọi con số trong câu trả lời đều do các hàm này tính.
Không có hàm nào ghi dữ liệu hay chuyển tiền."""
import calendar
from datetime import date, datetime, time, timedelta

import pandas as pd

from am_lich import ngay_am_sap_toi
from du_lieu import KHOAN_VAY

LOAI_NOI_BO = {"giai_ngan", "tu_chuyen", "hoan_tien"}
THU = {2: "Thứ Hai", 3: "Thứ Ba", 4: "Thứ Tư", 5: "Thứ Năm", 6: "Thứ Sáu", 7: "Thứ Bảy", 8: "Chủ nhật"}


# ---------- định dạng ----------
def tien(x) -> str:
    return f"{int(round(x)):,}".replace(",", ".") + " đồng"


def so(x) -> str:
    return f"{int(x):,}".replace(",", ".")


def tien_lam_tron(x) -> str:
    if x >= 1_000_000_000:
        return "khoảng " + f"{x / 1e9:.2f}".replace(".", ",") + " tỷ đồng"
    if x >= 1_000_000:
        return "khoảng " + f"{x / 1e6:.1f}".replace(".", ",") + " triệu đồng"
    return "khoảng " + f"{round(x, -4):,.0f}".replace(",", ".") + " đồng"


def gio(t) -> str:
    return f"{t.hour} giờ {t.minute:02d}"


def ngay(d: date, co_thu=True) -> str:
    s = f"{d.day}/{d.month}/{d.year}"
    return (THU[d.isoweekday() + 1] + ", " + s) if co_thu else s


# ---------- khung thời gian ----------
def khung_thoi_gian(spec, now: datetime):
    spec = spec or {"kieu": "hom_nay"}
    k = spec.get("kieu", "hom_nay")
    d0 = datetime.combine(now.date(), time(0, 0))
    if k == "x_phut_truoc":
        p = int(spec.get("so_phut") or 5)
        return now - timedelta(minutes=p), now, f"{p} phút qua"
    if k == "x_gio_truoc":
        g = int(spec.get("so_gio") or 1)
        return now - timedelta(hours=g), now, f"{g} giờ qua"
    if k == "sang_nay":
        return d0, min(now, d0 + timedelta(hours=12)), "sáng nay"
    if k == "chieu_nay":
        return d0 + timedelta(hours=12), min(now, d0 + timedelta(hours=18)), "chiều nay"
    if k == "toi_nay":
        return d0 + timedelta(hours=18), now, "tối nay"
    if k == "tu_gio":
        g, p = int(spec.get("gio") or 0), int(spec.get("phut") or 0)
        return d0 + timedelta(hours=g, minutes=p), now, f"từ {g} giờ {p:02d}"
    if k == "hom_qua":
        hq = now.date() - timedelta(days=1)
        return d0 - timedelta(days=1), d0, f"hôm qua ({hq.day}/{hq.month})"
    if k == "hom_kia":
        hk = now.date() - timedelta(days=2)
        return d0 - timedelta(days=2), d0 - timedelta(days=1), f"hôm kia ({hk.day}/{hk.month})"
    return d0, now, "hôm nay"


# ---------- tra tiền vào ----------
def tra_tien_vao(gd: pd.DataFrame, now: datetime, so_tien=None, khung=None):
    a, b, mo_ta = khung_thoi_gian(khung or ({"kieu": "hom_nay"}), now)
    vao = gd[(gd["thoi_gian"] <= now)]
    trong = vao[(vao["thoi_gian"] >= a) & (vao["thoi_gian"] <= b)]
    if so_tien:
        khop = trong[trong["so_tien"] == int(so_tien)]
    else:
        khop = trong
    gan_nhat = vao.iloc[-1] if len(vao) else None
    return dict(
        mo_ta=mo_ta, so_tien=int(so_tien) if so_tien else None,
        so_khop=len(khop), tong_khop=int(khop["so_tien"].sum()),
        cac_khoan=[dict(gio=gio(r.thoi_gian), so_tien=int(r.so_tien), nguoi=r.nguoi_chuyen) for r in khop.tail(5).itertuples()][::-1],
        gan_nhat=None if gan_nhat is None else dict(gio=gio(gan_nhat.thoi_gian), so_tien=int(gan_nhat.so_tien)),
    )


# ---------- tổng kết ----------
def _ky(ky, now: datetime):
    d = now.date()
    d0 = datetime.combine(d, time(0))
    if ky in ("hom_nay", "sang_nay", "chieu_nay"):
        a, b, mt = khung_thoi_gian({"kieu": ky}, now)
        lech = timedelta(days=1)
        return a, b, mt, a - lech, b - lech, "cùng giờ hôm qua"
    if ky == "hom_qua":
        hq = d - timedelta(days=1)
        return (d0 - timedelta(days=1), d0, f"hôm qua ({hq.day}/{hq.month})",
                d0 - timedelta(days=2), d0 - timedelta(days=1), "hôm kia")
    if ky == "hom_kia":
        hk = d - timedelta(days=2)
        return (d0 - timedelta(days=2), d0 - timedelta(days=1), f"hôm kia ({hk.day}/{hk.month})",
                d0 - timedelta(days=3), d0 - timedelta(days=2), "ngày trước đó")
    if ky == "tuan_nay":
        a = d0 - timedelta(days=d.weekday())
        return a, now, "tuần này", a - timedelta(days=7), now - timedelta(days=7), "cùng kỳ tuần trước"
    if ky == "tuan_truoc":
        a = d0 - timedelta(days=d.weekday() + 7)
        return a, a + timedelta(days=7), "tuần trước", a - timedelta(days=7), a, "tuần trước nữa"
    if ky == "thang_truoc":
        dau = (d.replace(day=1) - timedelta(days=1)).replace(day=1)
        a = datetime.combine(dau, time(0))
        b = datetime.combine(d.replace(day=1), time(0))
        dau2 = (dau - timedelta(days=1)).replace(day=1)
        return a, b, f"tháng {dau.month}", datetime.combine(dau2, time(0)), a, f"tháng {dau2.month}"
    if ky == "nam_nay":
        a = datetime.combine(date(d.year, 1, 1), time(0))
        try:
            now_ly = now.replace(year=d.year - 1)
        except ValueError:
            now_ly = now.replace(year=d.year - 1, day=28)
        return a, now, f"năm {d.year} (đến nay)", datetime.combine(date(d.year - 1, 1, 1), time(0)), now_ly, "cùng kỳ năm trước"
    # thang_nay (mặc định)
    a = datetime.combine(d.replace(day=1), time(0))
    thang_truoc = (d.replace(day=1) - timedelta(days=1))
    ngay_ss = min(d.day, calendar.monthrange(thang_truoc.year, thang_truoc.month)[1])
    a2 = datetime.combine(thang_truoc.replace(day=1), time(0))
    b2 = datetime.combine(thang_truoc.replace(day=ngay_ss), now.time())
    return a, now, f"tháng {d.month}", a2, b2, "cùng kỳ tháng trước"


TANG_2 = {"tuan_nay", "tuan_truoc", "thang_nay", "thang_truoc", "nam_nay"}


def tong_ket(gd: pd.DataFrame, now: datetime, ky="hom_nay"):
    a, b, mo_ta, a2, b2, mo_ta2 = _ky(ky, now)
    ban = gd[~gd["loai"].isin(LOAI_NOI_BO)]
    k1 = ban[(ban["thoi_gian"] >= a) & (ban["thoi_gian"] < b + timedelta(seconds=1))]
    k2 = ban[(ban["thoi_gian"] >= a2) & (ban["thoi_gian"] < b2 + timedelta(seconds=1))]
    loai_ra = gd[(gd["thoi_gian"] >= a) & (gd["thoi_gian"] <= b) & gd["loai"].isin(LOAI_NOI_BO)]
    gio_dong = None
    if len(k1):
        gio_dong = int(k1["thoi_gian"].dt.hour.value_counts().idxmax())
    t1, t2 = int(k1["so_tien"].sum()), int(k2["so_tien"].sum())
    return dict(ky=ky, mo_ta=mo_ta, tong=t1, so_khoan=len(k1), mo_ta_ss=mo_ta2, tong_ss=t2,
                chenh_pt=None if t2 == 0 else round((t1 - t2) / t2 * 100),
                gio_dong=gio_dong, so_khoan_loai_ra=len(loai_ra), tang=2 if ky in TANG_2 else 1)


# ---------- khoản vay ----------
def _lich_tra(kv):
    gd = kv["ngay_giai_ngan"]
    lich = []
    du_no = kv["goc"]
    goc_ky = kv["goc"] / kv["so_ky"]
    truoc = gd
    for i in range(1, kv["so_ky"] + 1):
        y, m = gd.year + (gd.month - 1 + i) // 12, (gd.month - 1 + i) % 12 + 1
        han = date(y, m, min(kv["ngay_tra"], calendar.monthrange(y, m)[1]))
        han_thuc = han + timedelta(days=1) if han.isoweekday() == 7 else han  # Điều 4.3
        so_ngay = (han - truoc).days
        lai = du_no * kv["lai_suat"] * so_ngay / 365
        lich.append(dict(ky=i, han=han, han_thuc=han_thuc, goc=goc_ky, lai=lai, du_no_dau=du_no, so_ngay=so_ngay))
        du_no -= goc_ky
        truoc = han
    return lich


def thong_tin_vay(ma_ho, hom_nay: date, hoi="ky_tra_toi", so_ngay_tre=None):
    kv = KHOAN_VAY.get(ma_ho)
    if not kv:
        return dict(co_vay=False)
    lich = _lich_tra(kv)
    toi = next((k for k in lich if k["han_thuc"] >= hom_nay), None)
    da_tra = [k for k in lich if k["han_thuc"] < hom_nay]
    du_no = kv["goc"] - sum(k["goc"] for k in da_tra)
    kq = dict(co_vay=True, so_hd=kv["so_hd"], lai_suat=kv["lai_suat"], du_no=round(du_no),
              so_ky_con=len(lich) - len(da_tra), hoi=hoi)
    if toi:
        kq.update(ky_toi=dict(han=toi["han_thuc"], doi_ngay=toi["han_thuc"] != toi["han"], goc=round(toi["goc"]),
                              lai=round(toi["lai"]), tong=round(toi["goc"] + toi["lai"]), con_ngay=(toi["han_thuc"] - hom_nay).days))
    if hoi == "tre_han" and toi:
        n = int(so_ngay_tre or 10)
        phat_goc = toi["goc"] * kv["lai_suat"] * 1.5 * n / 365
        phat_lai = toi["lai"] * 0.10 * n / 365
        kq["tre"] = dict(so_ngay=n, phat_goc=round(phat_goc), phat_lai=round(phat_lai),
                         tong_phat=round(phat_goc) + round(phat_lai), anh_huong_cic=n >= 10,
                         mac_dinh=so_ngay_tre is None)
    if hoi == "tra_truoc_han":
        thang = (hom_nay.year - kv["ngay_giai_ngan"].year) * 12 + hom_nay.month - kv["ngay_giai_ngan"].month
        ty_le = 0.01 if thang < 12 else (0.005 if thang < 24 else 0.0)
        kq["tra_truoc"] = dict(thang_thu=thang + 1, ty_le=ty_le)
    return kq


# ---------- nhắc lịch ----------
def giai_ngay(spec, hom_nay: date):
    """spec: {"kieu":"thu","thu":6} | {"kieu":"tuong_doi","so_ngay":1} | {"kieu":"duong","ngay":5,"thang":1}
    | {"kieu":"am","ngay":23,"thang":12}. Trả (date, mô tả)."""
    if not spec:
        return None, None
    k = spec.get("kieu")
    if k == "thu":
        t = int(spec.get("thu") or 0)
        if not 2 <= t <= 8:
            return None, None
        iso = t - 1  # Thứ Hai=1 ... Chủ nhật=7
        delta = (iso - hom_nay.isoweekday()) % 7
        delta = delta or 7
        d = hom_nay + timedelta(days=delta)
        return d, f"{THU[t]} ({d.day}/{d.month})"
    if k == "tuong_doi":
        n = int(spec.get("so_ngay") or 0)
        d = hom_nay + timedelta(days=n)
        return d, ngay(d)
    if k == "duong":
        dd = int(spec.get("ngay") or 0)
        if spec.get("thang"):  # có tháng: năm nay, chưa qua thì năm sau
            mm = int(spec["thang"])
            ung_vien = [(hom_nay.year, mm), (hom_nay.year + 1, mm)]
        else:  # "ngày 5" không kèm tháng: tháng này, đã qua thì tháng sau (không phải năm sau)
            sau = hom_nay.replace(day=1) + timedelta(days=32)
            ung_vien = [(hom_nay.year, hom_nay.month), (sau.year, sau.month)]
        for y, mm in ung_vien:
            try:
                d = date(y, mm, dd)
            except ValueError:
                continue
            if d >= hom_nay:
                return d, ngay(d)
        return None, None
    if k == "am":
        dd = int(spec.get("ngay") or 0)
        mm = spec.get("thang")
        mm = int(mm) if mm else None
        if not 1 <= dd <= 30:
            return None, None
        d = ngay_am_sap_toi(dd, mm, hom_nay)
        if not d:
            return None, None
        ten_thang = {1: "Giêng", 11: "Mười Một", 12: "Chạp"}.get(mm, str(mm)) if mm else None
        am = (f"{'mùng ' if dd <= 10 else ''}{dd} tháng {ten_thang} âm lịch" if mm else f"{'mùng ' if dd <= 10 else ''}{dd} âm lịch")
        if dd == 15 and not mm:
            am = "rằm (15 âm lịch)"
        return d, f"{am}, tức {ngay(d)}"
    return None, None
