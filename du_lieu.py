"""Sinh dữ liệu GIẢ LẬP 100% cho bản mẫu. Không dùng dữ liệu khách hàng thật.

- 3 hộ mẫu có giao dịch chi tiết: chị Lan (quán bún), anh Tâm (tạp hóa), cô Hoa (sạp vải, mới mở 4 tháng).
- 297 hộ tổng hợp theo tháng để phân cụm (tổng cộng 300 hộ).
"""
from dataclasses import dataclass
from functools import lru_cache
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from am_lich import am_sang_duong

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
NGAN_HANG = "Ngân hàng Demo"

HO_MAU = {
    "lan": dict(ten="Chị Lan", goi="chị", nghe="Quán bún", mo_ta="Bán buổi sáng, nhiều giao dịch nhỏ"),
    "tam": dict(ten="Anh Tâm", goi="anh", nghe="Tạp hóa", mo_ta="Bán đều cả ngày"),
    "hoa": dict(ten="Cô Hoa", goi="cô", nghe="Sạp vải", mo_ta="Mới mở tài khoản 4 tháng, bán theo mùa Tết, mùa cưới"),
}

# Khoản vay giả lập (Hợp đồng mẫu của "Ngân hàng Demo")
KHOAN_VAY = {
    "lan": dict(so_hd="HDV-2026-0315-***", goc=60_000_000, ngay_giai_ngan=date(2026, 3, 15),
                so_ky=24, lai_suat=0.095, ngay_tra=25),
    "tam": dict(so_hd="HDV-2025-0610-***", goc=100_000_000, ngay_giai_ngan=date(2025, 6, 10),
                so_ky=36, lai_suat=0.09, ngay_tra=10),
}

HO = ["NGUYEN", "TRAN", "LE", "PHAM", "HOANG", "HUYNH", "PHAN", "VU", "VO", "DANG", "BUI", "DO", "HO", "NGO", "DUONG"]
LOT = ["VAN", "THI", "MINH", "NGOC", "THANH", "DUC", "HOANG", "THU", "QUOC", "KIM"]
TEN = ["AN", "BINH", "CUONG", "DUNG", "HA", "HAI", "HANH", "HIEU", "HOA", "HUNG", "KHANH", "LINH", "LONG",
       "MAI", "NAM", "NGA", "PHUC", "QUAN", "SON", "TAM", "THAO", "TRANG", "TUAN", "VY", "YEN"]

# Nhịp theo tháng dương lịch của 3 kiểu hộ (trung bình = 1)
NHIP_KIEU = {
    "an_uong": [1.02, 0.90, 1.01, 1.00, 1.01, 1.00, 1.00, 1.01, 1.00, 1.00, 1.01, 1.04],
    "tap_hoa": [1.09, 0.97, 0.99, 1.00, 1.00, 1.00, 1.00, 1.00, 1.00, 1.00, 1.00, 1.02],
    "theo_mua": [1.53, 1.05, 0.93, 0.94, 0.66, 0.65, 0.65, 0.93, 0.93, 1.30, 1.31, 1.29],
}


def che_ten(ten: str) -> str:
    """NGUYEN VAN AN -> NGUYEN V*** A*"""
    p = ten.split()
    if len(p) == 1:
        return p[0][0] + "***"
    return " ".join([p[0]] + [x[0] + "***" for x in p[1:-1]] + [p[-1][0] + "*" * (len(p[-1]) - 1)])


_CAN_TEN = np.array([len(HO), len(LOT), len(TEN)])
_HO_A = np.array(HO, dtype=object)
_LOT_CHE = np.array([x[0] + "***" for x in LOT], dtype=object)
_TEN_CHE = np.array([x[0] + "*" * (len(x) - 1) for x in TEN], dtype=object)


def _ten_ngau_nhien(rng, n):
    """n tên ngẫu nhiên, đã che (vd NGUYEN V*** A*).

    Rút một lần cả mảng chỉ số: cho ra đúng chuỗi ngẫu nhiên như gọi rng.choice từng tên
    (đã kiểm), nhưng nhanh hơn hàng chục lần.
    """
    if n == 0:
        return np.empty(0, dtype=object)
    i = rng.integers(0, np.tile(_CAN_TEN, n)).reshape(n, 3)
    return _HO_A[i[:, 0]] + " " + _LOT_CHE[i[:, 1]] + " " + _TEN_CHE[i[:, 2]]


@lru_cache(maxsize=None)
def _ngay_tet(nam):
    return am_sang_duong(1, 1, nam)


def _gan_tet(d: date):
    """Số ngày từ d tới mùng 1 Tết gần nhất (âm: trước Tết, dương: sau Tết)."""
    t = _ngay_tet(d.year if d.month < 7 else d.year + 1)
    return (d - t).days


@dataclass
class CauHinhDemo:
    hom_nay: date
    gio_demo: time  # đồng hồ mô phỏng của buổi demo


def _sinh_ngay(rng, ma, d: date, den_gio: float | None):
    """Sinh giao dịch bán hàng của 1 hộ trong 1 ngày. Trả list (giờ thập phân, số tiền)."""
    wd = d.weekday()
    cuoi_tuan = wd >= 5
    k = _gan_tet(d)
    if ma == "lan":
        if 0 <= k <= 3:  # nghỉ Tết
            return []
        n = rng.normal(52, 7) * (1.3 if cuoi_tuan else 1.0) * NHIP_KIEU["an_uong"][d.month - 1]
        n = max(int(n), 0)
        gio = np.clip(rng.normal(7.3, 1.1, n), 5.75, 10.9)
        gia = rng.choice([35, 40, 45, 50, 60, 70, 80, 90, 100, 120],
                         p=[.22, .22, .16, .12, .08, .07, .05, .03, .03, .02], size=n) * 1000
    elif ma == "tam":
        if 0 <= k <= 2:
            return []
        he_so = 1.35 if -20 <= k < 0 else 1.0
        n = rng.normal(46, 6) * (1.1 if cuoi_tuan else 1.0) * NHIP_KIEU["tap_hoa"][d.month - 1] * he_so
        n = max(int(n), 0)
        gio = np.where(rng.random(n) < 0.5, rng.normal(8, 1.3, n), rng.normal(18, 1.6, n))
        gio = np.clip(gio, 6.5, 21.5)
        gia = np.round(np.exp(rng.normal(np.log(85_000), 0.7, n)), -3)
        gia = np.clip(gia, 10_000, 2_000_000)
    else:  # hoa
        if 0 <= k <= 5:
            return []
        he_thang = {8: 0.82, 9: 0.98, 10: 1.25, 11: 1.40, 12: 1.38, 1: 1.5}.get(d.month, 1.0)
        n = rng.normal(11, 2.5) * (1.2 if cuoi_tuan else 1.0) * he_thang
        n = max(int(n), 0)
        gio = np.clip(rng.normal(13, 2.8, n), 7.5, 18.5)
        gia = np.round(np.exp(rng.normal(np.log(520_000), 0.6, n)), -4)
        gia = np.clip(gia, 50_000, 8_000_000)
    rows = list(zip(gio, gia))
    if den_gio is not None:
        rows = [r for r in rows if r[0] < den_gio]
    return rows


def sinh_giao_dich(cfg: CauHinhDemo) -> pd.DataFrame:
    """Giao dịch tiền vào chi tiết của 3 hộ mẫu."""
    rng = np.random.default_rng(2026)
    bat_dau = {"lan": date(2025, 1, 1), "tam": date(2025, 1, 1), "hoa": cfg.hom_nay - timedelta(days=122)}
    gio_demo = cfg.gio_demo.hour + cfg.gio_demo.minute / 60
    khoi, rec = [], []
    for ma, d0 in bat_dau.items():
        d = d0
        while d <= cfg.hom_nay:
            la_hom_nay = d == cfg.hom_nay
            rows = _sinh_ngay(rng, ma, d, gio_demo - (5 / 60 if (la_hom_nay and ma == "lan") else 0) if la_hom_nay else None)
            if la_hom_nay and ma == "lan" and gio_demo >= 9.75:
                # kịch bản demo: không có khoản 150.000 nào trong 20 phút gần nhất; khoản gần nhất 120.000 lúc 9:41
                rows = [r for r in rows if not (r[1] == 150_000 and r[0] > gio_demo - 0.34)]
                rows = [r for r in rows if r[0] < 9 + 41 / 60]
                rows.append((9 + 41 / 60 + 12 / 3600, 120_000))
            names = _ten_ngau_nhien(rng, len(rows))
            khac_nh = rng.random(len(rows)) < 0.62
            if rows:
                g = np.array([r[0] for r in rows], dtype=float)
                giay = np.minimum(np.rint(g * 3600), 23 * 3600 + 59 * 60).astype("int64")
                khoi.append((ma, np.datetime64(d, "s") + giay.astype("timedelta64[s]"),
                             np.array([r[1] for r in rows]).astype("int64"), names, khac_nh))
            d += timedelta(days=1)
    # Giao dịch có mã nội bộ (bị loại khỏi tổng kết)
    for ma, kv in KHOAN_VAY.items():
        rec.append((ma, datetime.combine(kv["ngay_giai_ngan"], time(10, 5)), kv["goc"], "GIAI NGAN KHOAN VAY",
                    NGAN_HANG, "giai_ngan"))
    for ma, ten_tk in [("lan", "LE THI LAN"), ("tam", "TRAN MINH TAM"), ("hoa", "PHAM THI HOA")]:
        for m in range(6):
            d = cfg.hom_nay - timedelta(days=17 + 31 * m)
            if ma == "hoa" and d < bat_dau["hoa"]:
                continue
            rec.append((ma, datetime.combine(d, time(20, 15)), 5_000_000, che_ten(ten_tk) + " (TK cá nhân)",
                        NGAN_HANG, "tu_chuyen"))
        rec.append((ma, datetime.combine(cfg.hom_nay - timedelta(days=9), time(14, 2)), 35_000,
                    "HOAN TIEN MA DS-88213", NGAN_HANG, "hoan_tien"))
    ban = pd.DataFrame({
        "ho": np.concatenate([np.full(len(k[1]), k[0], dtype=object) for k in khoi]),
        "thoi_gian": np.concatenate([k[1] for k in khoi]),
        "so_tien": np.concatenate([k[2] for k in khoi]),
        "nguoi_chuyen": np.concatenate([k[3] for k in khoi]),
        "ngan_hang_gui": np.where(np.concatenate([k[4] for k in khoi]), "Ngân hàng khác", NGAN_HANG),
        "loai": "ban_hang",
    })
    df = pd.concat([ban, pd.DataFrame(rec, columns=list(ban.columns))], ignore_index=True)
    cutoff = datetime.combine(cfg.hom_nay, cfg.gio_demo)
    df = df[df["thoi_gian"] <= cutoff]
    return df.sort_values(["ho", "thoi_gian"]).reset_index(drop=True)


# ---------------- Dữ liệu tổng hợp cho phân cụm ----------------

def _dac_trung_tu_giao_dich(g: pd.DataFrame, hom_nay: date):
    ban = g[g["loai"] == "ban_hang"].copy()
    ban["ngay"] = ban["thoi_gian"].dt.date
    d0, d1 = ban["ngay"].min(), hom_nay
    so_ngay = (d1 - d0).days + 1
    gia_tb = ban["so_tien"].mean()
    so_khoan = len(ban) / so_ngay
    theo_ngay = ban.groupby("ngay")["so_tien"].sum()
    idx = pd.date_range(d0, d1).date
    theo_ngay = theo_ngay.reindex(idx, fill_value=0)
    wd = np.array([d.weekday() for d in idx])
    cuoi_tuan = theo_ngay[wd >= 5].mean() / max(theo_ngay[wd < 5].mean(), 1)
    # tiền vào bình quân mỗi ngày theo tháng (tháng đầu có thể chưa trọn nên dùng bình quân ngày)
    s_ngay = pd.Series(theo_ngay.values, index=pd.to_datetime(list(idx)))
    thang = s_ngay.groupby(s_ngay.index.to_period("M")).mean()
    thang = thang[thang.index < pd.Period(hom_nay, "M")]  # bỏ tháng hiện tại chưa trọn
    mua_vu = np.nan
    if len(thang) >= 12:
        t12 = thang.iloc[-12:]
        mua_vu = t12.max() / t12.mean()
    nhip = (thang / thang.mean()) if len(thang) else thang
    return dict(gia_tb=gia_tb, so_khoan_ngay=so_khoan, ty_le_cuoi_tuan=cuoi_tuan, mua_vu=mua_vu,
                so_thang=len(thang)), nhip


def sinh_ho_tong_hop(giao_dich: pd.DataFrame, hom_nay: date):
    """Trả (bảng đặc trưng 300 hộ, bảng nhịp tháng dài)."""
    rng = np.random.default_rng(7)
    thang_cuoi = pd.Period(hom_nay, "M") - 1
    cac_thang = pd.period_range(pd.Period("2025-01", "M"), thang_cuoi, freq="M")
    rows, nhip_rows = [], []
    kieu_ds = (["an_uong"] * 99) + (["tap_hoa"] * 99) + (["theo_mua"] * 99)
    for i, kieu in enumerate(kieu_ds):
        if kieu == "an_uong":
            gia = np.exp(rng.normal(np.log(42_000), 0.22)); sk = np.exp(rng.normal(np.log(68), 0.28)); ct = rng.normal(1.30, 0.08)
        elif kieu == "tap_hoa":
            gia = np.exp(rng.normal(np.log(120_000), 0.25)); sk = np.exp(rng.normal(np.log(52), 0.25)); ct = rng.normal(1.10, 0.06)
        else:
            gia = np.exp(rng.normal(np.log(650_000), 0.35)); sk = np.exp(rng.normal(np.log(10), 0.35)); ct = rng.normal(1.20, 0.10)
        base = np.array(NHIP_KIEU[kieu])
        series = np.array([base[p.month - 1] for p in cac_thang]) * rng.normal(1, 0.06 if kieu != "theo_mua" else 0.09, len(cac_thang))
        series = series / series.mean()
        mv = series[-12:].max() / series[-12:].mean()
        rows.append(dict(ma=f"H{i + 1:03d}", ten=f"Hộ tổng hợp {i + 1:03d}", kieu_sinh=kieu, gia_tb=gia,
                         so_khoan_ngay=sk, ty_le_cuoi_tuan=ct, mua_vu=mv, so_thang=len(cac_thang), ho_mau=False))
        for p, v in zip(cac_thang, series):
            nhip_rows.append(dict(ma=f"H{i + 1:03d}", thang=p.month, ky=str(p), nhip=v))
    for ma in ["lan", "tam", "hoa"]:
        dt, nhip = _dac_trung_tu_giao_dich(giao_dich[giao_dich["ho"] == ma], hom_nay)
        rows.append(dict(ma=ma, ten=HO_MAU[ma]["ten"] + " – " + HO_MAU[ma]["nghe"], kieu_sinh="ho_mau", ho_mau=True, **dt))
        for p, v in nhip.items():
            nhip_rows.append(dict(ma=ma, thang=p.month, ky=str(p), nhip=float(v)))
    return pd.DataFrame(rows), pd.DataFrame(nhip_rows)
