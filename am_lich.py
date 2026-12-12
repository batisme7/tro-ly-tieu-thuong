"""Quy đổi Âm lịch Việt Nam <-> Dương lịch (múi giờ UTC+7).

Thuật toán thiên văn của Hồ Ngọc Đức (công bố công khai), viết lại bằng Python.
Dùng để hiểu các cách nói như "mùng 1", "rằm", "23 tháng Chạp".
"""
import math
from datetime import date

TZ = 7.0


def _jd_from_date(dd, mm, yy):
    a = (14 - mm) // 12
    y = yy + 4800 - a
    m = mm + 12 * a - 3
    jd = dd + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    if jd < 2299161:
        jd = dd + (153 * m + 2) // 5 + 365 * y + y // 4 - 32083
    return jd


def _jd_to_date(jd):
    if jd > 2299160:
        a = jd + 32044
        b = (4 * a + 3) // 146097
        c = a - (b * 146097) // 4
    else:
        b = 0
        c = jd + 32082
    d = (4 * c + 3) // 1461
    e = c - (1461 * d) // 4
    m = (5 * e + 2) // 153
    day = e - (153 * m + 2) // 5 + 1
    month = m + 3 - 12 * (m // 10)
    year = b * 100 + d - 4800 + m // 10
    return date(year, month, day)


def _new_moon(k):
    T = k / 1236.85
    T2 = T * T
    T3 = T2 * T
    dr = math.pi / 180
    jd1 = 2415020.75933 + 29.53058868 * k + 0.0001178 * T2 - 0.000000155 * T3
    jd1 = jd1 + 0.00033 * math.sin((166.56 + 132.87 * T - 0.009173 * T2) * dr)
    M = 359.2242 + 29.10535608 * k - 0.0000333 * T2 - 0.00000347 * T3
    Mpr = 306.0253 + 385.81691806 * k + 0.0107306 * T2 + 0.00001236 * T3
    F = 21.2964 + 390.67050646 * k - 0.0016528 * T2 - 0.00000239 * T3
    C1 = (0.1734 - 0.000393 * T) * math.sin(M * dr) + 0.0021 * math.sin(2 * dr * M)
    C1 = C1 - 0.4068 * math.sin(Mpr * dr) + 0.0161 * math.sin(dr * 2 * Mpr)
    C1 = C1 - 0.0004 * math.sin(dr * 3 * Mpr)
    C1 = C1 + 0.0104 * math.sin(dr * 2 * F) - 0.0051 * math.sin(dr * (M + Mpr))
    C1 = C1 - 0.0074 * math.sin(dr * (M - Mpr)) + 0.0004 * math.sin(dr * (2 * F + M))
    C1 = C1 - 0.0004 * math.sin(dr * (2 * F - M)) - 0.0006 * math.sin(dr * (2 * F + Mpr))
    C1 = C1 + 0.0010 * math.sin(dr * (2 * F - Mpr)) + 0.0005 * math.sin(dr * (2 * Mpr + M))
    if T < -11:
        deltat = 0.001 + 0.000839 * T + 0.0002261 * T2 - 0.00000845 * T3 - 0.000000081 * T * T3
    else:
        deltat = -0.000278 + 0.000265 * T + 0.000262 * T2
    return jd1 + C1 - deltat


def _sun_longitude(jdn):
    T = (jdn - 2451545.0) / 36525
    T2 = T * T
    dr = math.pi / 180
    M = 357.52910 + 35999.05030 * T - 0.0001559 * T2 - 0.00000048 * T * T2
    L0 = 280.46645 + 36000.76983 * T + 0.0003032 * T2
    DL = (1.914600 - 0.004817 * T - 0.000014 * T2) * math.sin(dr * M)
    DL = DL + (0.019993 - 0.000101 * T) * math.sin(dr * 2 * M) + 0.000290 * math.sin(dr * 3 * M)
    L = (L0 + DL) * dr
    return L - math.pi * 2 * math.floor(L / (math.pi * 2))


def _new_moon_day(k):
    return int(math.floor(_new_moon(k) + 0.5 + TZ / 24))


def _sun_long_sector(day_number):
    return int(math.floor(_sun_longitude(day_number - 0.5 - TZ / 24) / math.pi * 6))


def _lunar_month11(yy):
    off = _jd_from_date(31, 12, yy) - 2415021
    k = int(math.floor(off / 29.530588853))
    nm = _new_moon_day(k)
    if _sun_long_sector(nm) >= 9:
        nm = _new_moon_day(k - 1)
    return nm


def _leap_month_offset(a11):
    k = int(math.floor((a11 - 2415021.076998695) / 29.530588853 + 0.5))
    i = 1
    arc = _sun_long_sector(_new_moon_day(k + i))
    while True:
        last = arc
        i += 1
        arc = _sun_long_sector(_new_moon_day(k + i))
        if not (arc != last and i < 14):
            break
    return i - 1


def duong_sang_am(d: date):
    """Trả về (ngày, tháng, năm âm, nhuận?)."""
    day_number = _jd_from_date(d.day, d.month, d.year)
    k = int(math.floor((day_number - 2415021.076998695) / 29.530588853))
    month_start = _new_moon_day(k + 1)
    if month_start > day_number:
        month_start = _new_moon_day(k)
    a11 = _lunar_month11(d.year)
    b11 = a11
    if a11 >= month_start:
        lunar_year = d.year
        a11 = _lunar_month11(d.year - 1)
    else:
        lunar_year = d.year + 1
        b11 = _lunar_month11(d.year + 1)
    lunar_day = day_number - month_start + 1
    diff = int(math.floor((month_start - a11) / 29))
    leap = False
    lunar_month = diff + 11
    if b11 - a11 > 365:
        leap_diff = _leap_month_offset(a11)
        if diff >= leap_diff:
            lunar_month = diff + 10
            if diff == leap_diff:
                leap = True
    if lunar_month > 12:
        lunar_month -= 12
    if lunar_month >= 11 and diff < 4:
        lunar_year -= 1
    return lunar_day, lunar_month, lunar_year, leap


def am_sang_duong(ngay, thang, nam, nhuan=False):
    """Ngày âm -> date dương. Trả None nếu không có ngày đó."""
    if thang < 11:
        a11 = _lunar_month11(nam - 1)
        b11 = _lunar_month11(nam)
    else:
        a11 = _lunar_month11(nam)
        b11 = _lunar_month11(nam + 1)
    k = int(math.floor(0.5 + (a11 - 2415021.076998695) / 29.530588853))
    off = thang - 11
    if off < 0:
        off += 12
    if b11 - a11 > 365:
        leap_off = _leap_month_offset(a11)
        leap_month = leap_off - 2
        if leap_month < 0:
            leap_month += 12
        if nhuan and thang != leap_month:
            return None
        elif nhuan or off >= leap_off:
            off += 1
    month_start = _new_moon_day(k + off)
    # tháng âm chỉ có 29 hoặc 30 ngày
    next_start = _new_moon_day(k + off + 1)
    if ngay > next_start - month_start:
        ngay = next_start - month_start  # "30" của tháng thiếu -> ngày cuối tháng
    return _jd_to_date(month_start + ngay - 1)


def ngay_am_sap_toi(ngay, thang, tu_ngay: date):
    """Lần gần nhất (>= tu_ngay) của ngày âm ngay/thang. thang=None: tháng âm hiện tại hoặc kế tiếp."""
    d0, m0, y0, _ = duong_sang_am(tu_ngay)
    if thang is None:
        for (m, y) in [(m0, y0), (m0 % 12 + 1, y0 + (1 if m0 == 12 else 0))]:
            kq = am_sang_duong(ngay, m, y)
            if kq and kq >= tu_ngay:
                return kq
        return None
    for y in (y0, y0 + 1):
        kq = am_sang_duong(ngay, thang, y)
        if kq and kq >= tu_ngay:
            return kq
    return None


def tet_sap_toi(tu_ngay: date) -> date:
    return ngay_am_sap_toi(1, 1, tu_ngay)
