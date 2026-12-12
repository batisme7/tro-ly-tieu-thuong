"""Học máy phân cụm hộ theo nhịp dòng tiền (K-means) và gợi ý đúng lúc."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from am_lich import tet_sap_toi

DAC_TRUNG = ["log_gia_tb", "log_so_khoan", "ty_le_cuoi_tuan", "mua_vu"]
TEN_DAC_TRUNG = {
    "log_gia_tb": "giá trị trung bình mỗi khoản tiền vào",
    "log_so_khoan": "số khoản tiền vào mỗi ngày",
    "ty_le_cuoi_tuan": "tỷ lệ tiền vào cuối tuần so với ngày thường",
    "mua_vu": "độ mùa vụ (tháng cao nhất ÷ trung bình tháng)",
}
TEN_THANG = {1: "tháng 1", 2: "tháng 2", 3: "tháng 3", 4: "tháng 4", 5: "tháng 5", 6: "tháng 6",
             7: "tháng 7", 8: "tháng 8", 9: "tháng 9", 10: "tháng 10", 11: "tháng 11", 12: "tháng 12"}


class MoHinhCum:
    def __init__(self, dac_trung: pd.DataFrame, nhip: pd.DataFrame, k=3, seed=42):
        df = dac_trung.copy()
        df["log_gia_tb"] = np.log10(df["gia_tb"])
        df["log_so_khoan"] = np.log10(df["so_khoan_ngay"])
        du = df[df["mua_vu"].notna()]  # hộ đủ 12 tháng dữ liệu
        self.scaler = StandardScaler().fit(du[DAC_TRUNG])
        X = self.scaler.transform(du[DAC_TRUNG])
        self.km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X)
        df["cum"] = -1
        df.loc[du.index, "cum"] = self.km.labels_
        df["xep_bang"] = np.where(df["mua_vu"].notna(), "4 đặc trưng", "3 đặc trưng đầu (chưa đủ 12 tháng)")
        for i in df.index[df["mua_vu"].isna()]:
            df.loc[i, "cum"] = self.xep_cum_ho_moi(df.loc[i])
        df["cum"] = df["cum"].astype(int)
        self.df = df
        # nhịp theo tháng của từng cụm (chỉ dùng hộ đủ dữ liệu)
        nh = nhip.merge(df[["ma", "cum"]], on="ma")
        nh = nh[nh["ma"].isin(du["ma"])]
        self.nhip_cum = nh.groupby(["cum", "thang"])["nhip"].mean().unstack(0)
        self.nhip_cum = self.nhip_cum / self.nhip_cum.mean()
        self.nhip_ho = nhip
        self.ten_cum = self._dat_ten()

    def _dat_ten(self):
        tam = pd.DataFrame(self.scaler.inverse_transform(self.km.cluster_centers_), columns=DAC_TRUNG)
        ten = {}
        mua = int(tam["mua_vu"].idxmax())
        ten[mua] = "Bán theo mùa"
        con = [c for c in tam.index if c != mua]
        nho = min(con, key=lambda c: tam.loc[c, "log_gia_tb"])
        ten[nho] = "Nhiều đơn nhỏ"
        for c in con:
            if c != nho:
                ten[c] = "Bán đều quanh năm"
        return ten

    def xep_cum_ho_moi(self, hang):
        """Hộ chưa đủ 12 tháng: xếp vào cụm có tâm gần nhất theo 3 đặc trưng đầu."""
        x = np.array([np.log10(hang["gia_tb"]), np.log10(hang["so_khoan_ngay"]), hang["ty_le_cuoi_tuan"], 0.0])
        z = (x - self.scaler.mean_) / self.scaler.scale_
        d = ((self.km.cluster_centers_[:, :3] - z[:3]) ** 2).sum(axis=1)
        return int(np.argmin(d))

    def thong_tin_ho(self, ma):
        h = self.df[self.df["ma"] == ma].iloc[0]
        c = int(h["cum"])
        tv = self.df[(self.df["cum"] == c) & (~self.df["ho_mau"])]
        return dict(cum=c, ten_cum=self.ten_cum[c], xep_bang=h["xep_bang"], so_thang=int(h["so_thang"]),
                    gia_tb=float(h["gia_tb"]), so_khoan_ngay=float(h["so_khoan_ngay"]),
                    ty_le_cuoi_tuan=float(h["ty_le_cuoi_tuan"]),
                    cum_gia_tb=float(tv["gia_tb"].median()), cum_so_khoan=float(tv["so_khoan_ngay"].median()),
                    cum_cuoi_tuan=float(tv["ty_le_cuoi_tuan"].median()), so_ho_cum=int((self.df["cum"] == c).sum()))

    def goi_y(self, ma, hom_nay: date):
        """Gợi ý đúng lúc dựa vào nhịp của cụm. Không nêu số tiền vay, không nói khả năng được duyệt."""
        tt = self.thong_tin_ho(ma)
        nhip = self.nhip_cum[tt["cum"]]
        tet = tet_sap_toi(hom_nay)
        con_ngay = (tet - hom_nay).days
        thang_tet = (tet - timedelta(days=21)).month  # mua sắm Tết dồn vào khoảng 3 tuần trước Tết
        if tt["ten_cum"] == "Bán theo mùa" and 0 < con_ngay <= 60 and nhip.get(thang_tet, 1) >= 1.2:
            tang = round((nhip[thang_tet] - 1) * 100)
            return dict(loai="truoc_tet", con_ngay=con_ngay, tang=tang, thang=thang_tet, thong_tin=tt)
        # mùa cao điểm khác trong 2 tháng tới
        for buoc in (1, 2):
            m = (hom_nay.month - 1 + buoc) % 12 + 1
            if nhip.get(m, 1) >= 1.25:
                return dict(loai="mua_cao_diem", thang=m, tang=round((nhip[m] - 1) * 100), thong_tin=tt)
        return None
