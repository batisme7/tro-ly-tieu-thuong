"""Giao diện mô phỏng khung chat trên điện thoại (bật/tắt bằng công tắc ở thanh bên).

Chỉ thay phần HIỂN THỊ của tab Trợ lý. Bộ lọc, AI, hàm nghiệp vụ, kiểm tra tự động dùng chung với giao diện gốc.
Không dùng logo, tên hay biểu tượng Zalo; "Ngân hàng Demo" là tên giả định.
"""
import hashlib
import html
import inspect

import streamlit as st
from streamlit.errors import StreamlitAPIException


def _ho_tro(ham, ten):
    try:
        return ten in inspect.signature(ham).parameters
    except (TypeError, ValueError):
        return False


# Streamlit cũ thiếu vài tùy chọn thì vẫn chạy, chỉ kém tiện hơn một chút.
CO_TU_CUON = _ho_tro(st.container, "autoscroll")
CO_HANG_NGANG = _ho_tro(st.container, "horizontal")
CO_MIC = _ho_tro(st.chat_input, "accept_audio")

# st.fragment: khi chat, chỉ khung chat chạy lại (không vẽ lại thanh bên, biểu đồ phân cụm, tab đo kiểm…)
_MANH = getattr(st, "fragment", None) or (lambda f: f)


def _chay_lai(ca_app=False):
    """Chạy lại riêng khung chat nếu được; không được (lượt đang chạy toàn app) thì chạy lại cả app."""
    if not ca_app:
        try:
            st.rerun(scope="fragment")
        except (StreamlitAPIException, TypeError):
            pass
    st.rerun()


XANH = "#1764e8"
CSS = f"""
<style>
/* không làm mờ trang trong lúc đang chạy lại → bớt cảm giác giật */
[data-stale="true"], .stale-element {{ opacity: 1 !important; transition: none !important; }}
[data-testid="stStatusWidget"] {{ visibility: hidden; }}

/* ---- khung máy ---- */
.st-key-dt_khung {{
  max-width: 392px; margin: 4px auto 0; gap: 0 !important;
  background: #e6ebf2; border: 11px solid #16181d; border-radius: 46px;
  overflow: hidden; box-shadow: 0 22px 48px rgba(16, 24, 40, .22);
}}
.st-key-dt_khung > div {{ width: 100%; }}
.st-key-dt_khung .element-container {{ margin: 0; }}
/* Streamlit đặt lề âm -1rem dưới mỗi khối chữ → bù lại để bong bóng không hụt, chữ không đè tiêu đề */
.st-key-dt_khung [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
.dt-dau {{ background: {XANH}; color: #fff; padding: 8px 16px 10px; }}
.dt-trangthai {{ display: flex; justify-content: space-between; align-items: center;
  font-size: 12px; font-weight: 600; letter-spacing: .02em; opacity: .95; padding: 0 6px 8px; }}
.dt-tai {{ width: 86px; height: 20px; background: #16181d; border-radius: 12px; }}
.dt-tieude {{ display: flex; align-items: center; gap: 10px; }}
.dt-lui {{ font-size: 26px; line-height: 1; margin-top: -3px; opacity: .9; }}
.dt-anh {{ width: 38px; height: 38px; border-radius: 50%; background: #fff; color: {XANH};
  display: grid; place-items: center; font-weight: 800; font-size: 14px; flex: none; }}
.dt-ten {{ flex: 1; min-width: 0; line-height: 1.25; }}
.dt-ten b {{ display: block; font-size: 15px; }}
.dt-ten small {{ font-size: 11.5px; opacity: .85; }}
.dt-menu {{ font-size: 20px; opacity: .9; }}

/* ---- màn hình tin nhắn ---- */
.st-key-dt_man_hinh {{ padding: 12px 10px 10px !important; gap: 8px !important;
  height: clamp(300px, calc(100vh - 430px), 460px) !important; }}  /* co theo màn hình: laptop/máy chiếu nhỏ vẫn thấy ô nhập */
/* bớt khoảng trắng đầu trang khi ở chế độ điện thoại */
[data-testid="stMainBlockContainer"], .block-container {{ padding-top: 3.6rem !important; }}
.dt-ngay {{ text-align: center; margin: 0 0 2px; line-height: 1.6; }}
.dt-ngay span {{ display: inline-block; background: rgba(0,0,0,.18); color: #fff; font-size: 11px; padding: 2px 10px; border-radius: 10px; }}
.st-key-dt_man_hinh .element-container:has(.dt-dau-tin) {{ display: none; }}
.st-key-dt_man_hinh [data-testid="stChatMessage"] {{
  background: transparent !important; padding: 0 !important; gap: 6px; align-items: flex-end;
}}
.st-key-dt_man_hinh [data-testid="stChatMessage"] > div:first-child {{
  width: 28px; height: 28px; min-width: 28px; font-size: 15px; background: #fff; border-radius: 50%;
}}
.st-key-dt_man_hinh [data-testid="stChatMessageContent"] {{
  flex: 0 1 auto; width: auto; max-width: 84%; min-width: 0;
  background: #fff; color: #1d2433; border-radius: 16px 16px 16px 5px;
  padding: 7px 11px 8px; box-shadow: 0 1px 1px rgba(16,24,40,.08); font-size: 14.2px; line-height: 1.45;
}}
.st-key-dt_man_hinh [data-testid="stChatMessageContent"] p {{ margin-bottom: .35em; font-size: 14.2px; }}
.st-key-dt_man_hinh [data-testid="stChatMessageContent"] p:last-child {{ margin-bottom: 0 !important; }}
.st-key-dt_man_hinh [data-testid="stChatMessageContent"] li {{ font-size: 14.2px; }}
.st-key-dt_man_hinh [data-testid="stChatMessageContent"] ul:last-child,
.st-key-dt_man_hinh [data-testid="stChatMessageContent"] ol:last-child {{ margin-bottom: 0 !important; }}
.st-key-dt_man_hinh [data-testid="stChatMessageContent"] li:last-child {{ margin-bottom: 0; padding-bottom: 0; }}
.st-key-dt_man_hinh [data-testid="stChatMessage"]:has(.dt-khach) {{ justify-content: flex-end; }}
.st-key-dt_man_hinh [data-testid="stChatMessage"]:has(.dt-khach) > div:first-child {{ display: none; }}
.st-key-dt_man_hinh [data-testid="stChatMessage"]:has(.dt-khach) [data-testid="stChatMessageContent"] {{
  background: #d3e4ff; border-radius: 16px 16px 5px 16px; margin: 0 0 0 auto;
}}
.dt-da-xem {{ text-align: right; font-size: 11px; color: #7a8599; margin: -4px 4px 0 0; }}

/* nút bấm nhanh dưới tin của trợ lý */
.st-key-dt_man_hinh .stButton button {{
  border-radius: 999px; border: 1px solid {XANH}; color: {XANH}; background: #fff;
  padding: 2px 12px; min-height: 30px; font-size: 13px; font-weight: 600;
}}
.st-key-dt_man_hinh .stButton button:hover {{ background: #eef4ff; }}

/* "đang soạn tin" */
.dt-go {{ display: inline-flex; gap: 4px; padding: 4px 2px; }}
.dt-go i {{ width: 7px; height: 7px; border-radius: 50%; background: #9aa5b8; animation: dt-nhay 1s infinite; }}
.dt-go i:nth-child(2) {{ animation-delay: .15s; }}
.dt-go i:nth-child(3) {{ animation-delay: .3s; }}
@keyframes dt-nhay {{ 0%, 60%, 100% {{ transform: translateY(0); opacity: .5; }} 30% {{ transform: translateY(-4px); opacity: 1; }} }}
@media (prefers-reduced-motion: reduce) {{ .dt-go i {{ animation: none; }} }}

/* ---- câu hỏi gợi ý (cuộn ngang) + ô nhập ---- */
.st-key-dt_goi_y {{
  background: #fff; padding: 7px 10px 2px; flex-wrap: nowrap !important; overflow-x: auto;
  gap: 6px !important; scrollbar-width: none; border-top: 1px solid #e3e7ee;
}}
.st-key-dt_goi_y::-webkit-scrollbar {{ display: none; }}
.st-key-dt_goi_y > div {{ flex: none !important; width: auto !important; }}
.st-key-dt_goi_y .stButton button {{
  white-space: nowrap; border-radius: 999px; background: #f1f4f9; border: 1px solid #dfe5ee;
  color: #2b3445; font-size: 12.5px; padding: 1px 11px; min-height: 28px;
}}
.st-key-dt_nhap {{ background: #fff; padding: 6px 10px 16px; }}
.st-key-dt_nhap [data-testid="stChatInput"] {{ border-radius: 22px; background: #f1f4f9; }}
.st-key-dt_nhap [data-testid="stChatInput"]:focus-within,
.st-key-dt_nhap [data-testid="stChatInput"] > div:focus-within {{ border-color: {XANH} !important; box-shadow: 0 0 0 1px {XANH}33 !important; }}

/* ---- màn hình hẹp (mở bằng điện thoại): bỏ viền máy, khung chat tràn màn hình như app thật ---- */
@media (max-width: 640px) {{
  [data-testid="stMainBlockContainer"], .block-container {{ padding-left: .5rem !important; padding-right: .5rem !important; }}
  .st-key-dt_khung {{ max-width: none; width: calc(100% + 1rem) !important; margin: -.4rem -.5rem 0; border: 0; border-radius: 0; box-shadow: none; }}
  .dt-trangthai {{ display: none; }}            /* điện thoại thật đã có thanh trạng thái */
  .dt-dau {{ padding: 10px 12px; }}
  .st-key-dt_man_hinh {{ height: clamp(320px, calc(100dvh - 300px), 900px) !important; }}
  .st-key-dt_man_hinh [data-testid="stChatMessageContent"] {{ max-width: 86%; }}
  .st-key-dt_nhap textarea {{ font-size: 16px !important; }}   /* iPhone không tự phóng to khi bấm vào ô nhập */
  .dt-chu-thich {{ margin-top: 6px; }}
}}
.dt-chu-thich {{ max-width: 392px; margin: 10px auto 0; text-align: center; color: #6b7487; font-size: 12px; line-height: 1.45; }}
</style>
"""


def _la_dien_thoai() -> bool:
    """Mở bằng điện thoại thật? (dựa vào User-Agent; lỗi hoặc không rõ thì coi như máy tính)"""
    try:
        ua = st.context.headers.get("User-Agent") or ""
    except Exception:  # noqa: BLE001
        return False
    return "Mobi" in ua or "iPhone" in ua


def _dau_may(gio: str, ho_ten: str) -> str:
    return (
        "<div class='dt-dau'>"
        f"<div class='dt-trangthai'><span>{gio}</span><span class='dt-tai'></span><span>4G ▮▮▮</span></div>"
        "<div class='dt-tieude'><span class='dt-lui'>‹</span><div class='dt-anh'>ND</div>"
        "<div class='dt-ten'><b>Ngân hàng Demo</b>"
        f"<small>Tài khoản chính thức · đang chat với {html.escape(ho_ten)}</small></div>"
        "<span class='dt-menu'>⋯</span></div></div>"
    )


def _tin(vai: str):
    """Một bong bóng chat. Dấu ẩn bên trong để CSS biết tin của khách (canh phải)."""
    khoi = st.chat_message("user" if vai == "user" else "assistant", avatar=None if vai == "user" else "🏦")
    with khoi:
        st.markdown(f"<span class='dt-dau-tin {'dt-khach' if vai == 'user' else 'dt-bot'}'></span>",
                    unsafe_allow_html=True)
    return khoi


def _ve_tin(c, tin):
    with _tin(tin["vai"]):
        st.markdown(tin["noi_dung"])
        if tin.get("am_thanh"):
            st.audio(tin["am_thanh"])
        if tin["vai"] == "assistant":
            da_bam = tin.get("da_bam") or []
            con_lai = [] if set(da_bam) & c.KHOA_TAT_CA else [n for n in tin.get("nut", []) if n["id"] not in da_bam]
            if con_lai:
                with _hang_nut(f"dt_hang_{tin['id']}"):
                    for n in con_lai:
                        st.button(n["nhan"], key=f"dt_nut_{tin['id']}_{n['id']}", on_click=_bam, args=(c, tin, n))


def _hang_nut(key):
    if CO_HANG_NGANG:
        return st.container(horizontal=True, key=key, gap="small")
    return st.container(key=key)


def ve_dien_thoai(c):
    """c: SimpleNamespace do app.py truyền vào (hàm xử lý + trạng thái), để dùng chung logic với giao diện gốc."""
    st.markdown(CSS, unsafe_allow_html=True)
    _khung_chat(c)


# ---- callback: chạy TRƯỚC lượt vẽ, nên lượt vẽ đầu tiên đã có bong bóng của khách + "đang soạn tin" ----
def _gui_cau(c, cau):
    c.them_khach(cau)
    st.session_state.dt_cho = dict(loai="chu", cau=cau)


def _gui_o_nhap(c):
    v = st.session_state.get("dt_o_nhap")
    if v is None or st.session_state.get("dt_cho"):
        return
    chu = v if isinstance(v, str) else (v.get("text") or "")
    am = None if isinstance(v, str) else v.get("audio")
    if am is not None:
        st.session_state.dt_cho = dict(loai="am_thanh", du_lieu=am.getvalue())
    elif chu.strip():
        _gui_cau(c, chu.strip())


def _bam(c, tin, n):
    c.bam_nut(tin, n)
    if n["id"] == "xac_nhan_nhac":  # lời nhắc mới → thanh bên phải vẽ lại danh sách
        st.session_state.dt_ca_app = True


@_MANH
def _khung_chat(c):
    ss = st.session_state
    if ss.pop("dt_ca_app", False):
        st.rerun()  # chạy lại cả app một lần để thanh bên cập nhật
    cho = ss.get("dt_cho")  # tin đang chờ trả lời: hiện "đang soạn tin" rồi mới xử lý

    dt = _la_dien_thoai()
    if dt:
        trai = st.container()
        phai = st.expander("🔍 Phía sau màn hình (cho Ban giám khảo)", expanded=False)
    else:
        trai, phai = st.columns([5, 6], gap="large")
    with trai:
        with st.container(key="dt_khung"):
            st.markdown(_dau_may(c.now.strftime("%H:%M"), c.H["ten"]), unsafe_allow_html=True)
            tham_so = dict(height=440, border=False, key="dt_man_hinh")
            if CO_TU_CUON:
                tham_so["autoscroll"] = True
            with st.container(**tham_so):
                st.markdown(f"<div class='dt-ngay'><span>Hôm nay, {c.now.strftime('%H:%M')}</span></div>",
                            unsafe_allow_html=True)
                ds = c.ds_tin()
                vi_tri_khach_cuoi = max((i for i, t in enumerate(ds) if t["vai"] == "user"), default=-1)
                for i, tin in enumerate(ds):
                    _ve_tin(c, tin)
                    if i == vi_tri_khach_cuoi and not cho:
                        st.markdown("<div class='dt-da-xem'>Đã xem</div>", unsafe_allow_html=True)
                if cho:
                    # Cùng một lượt: hiện "đang soạn tin" → xử lý → thay bằng câu trả lời. Không cần chạy lại
                    # (mỗi lần chạy lại tốn thêm ~0,1 s đi vòng qua trình duyệt).
                    o = st.empty()
                    with o.container():
                        if cho["loai"] == "am_thanh":
                            with _tin("user"):
                                st.markdown("🎙️ _Tin thoại_")
                        with _tin("assistant"):
                            st.markdown("<span class='dt-go'><i></i><i></i><i></i></span>", unsafe_allow_html=True)
                    n_truoc = len(ds)
                    so_nhac = len(ss.trang_thai.get(c.ma, {}).get("nhac", []))
                    try:
                        if cho["loai"] == "am_thanh":
                            c.xu_ly_am_thanh(cho["du_lieu"], None)
                        else:
                            c.xu_ly_chu(cho["cau"])
                    finally:
                        ss.dt_cho = None
                    cho = None
                    ds = c.ds_tin()
                    with o.container():
                        moi = ds[n_truoc:]
                        for j, tin in enumerate(moi):
                            if j == 0 and tin["vai"] == "assistant":
                                st.markdown("<div class='dt-da-xem'>Đã xem</div>", unsafe_allow_html=True)
                            _ve_tin(c, tin)
                            if tin["vai"] == "user" and j + 1 < len(moi) and moi[j + 1]["vai"] == "assistant":
                                st.markdown("<div class='dt-da-xem'>Đã xem</div>", unsafe_allow_html=True)
                    # danh sách lời nhắc đổi (vd khách nhắn "hủy nhắc") → thanh bên cần vẽ lại (làm ở cuối lượt)
                    if len(ss.trang_thai.get(c.ma, {}).get("nhac", [])) != so_nhac:
                        ss.dt_ca_app = True

            with _hang_nut("dt_goi_y"):
                for j, cau in enumerate(c.cau_goi_y):
                    st.button(cau, key=f"dt_goi_y_{c.ma}_{j}", disabled=bool(cho), on_click=_gui_cau, args=(c, cau))

            with st.container(key="dt_nhap"):
                tham_so = dict(key="dt_o_nhap", disabled=bool(cho), on_submit=_gui_o_nhap, args=(c,))
                if CO_MIC:
                    tham_so["accept_audio"] = True
                st.chat_input("Nhắn tin", **tham_so)
        st.markdown(
            "<div class='dt-chu-thich'>Mô phỏng giao diện chat trên điện thoại – bản mẫu chưa kết nối Zalo OA.<br>"
            "“Ngân hàng Demo” là tên giả định, dữ liệu 100% giả lập.</div>", unsafe_allow_html=True)

    with phai:
        _bang_bgk(c, ds, dt)

    if ss.pop("dt_ca_app", False):
        st.rerun()


def _bang_bgk(c, ds, dt=False):
    if not dt:
        st.markdown("#### Phía sau màn hình")
    st.caption("Phần này dành cho Ban giám khảo. Người dùng thật chỉ thấy khung chat"
               + (" phía trên." if dt else " bên trái."))
    tin_bot = [t for t in ds if t["vai"] == "assistant" and t.get("vet")]
    if c.minh_bach:
        if tin_bot:
            cuoi = tin_bot[-1]
            dong = "**Tin trả lời gần nhất**"
            if cuoi.get("ms"):
                dong += f" · xử lý {cuoi['ms']} ms"
            if cuoi.get("nguon"):
                dong += f" · hiểu ý định bằng: {cuoi['nguon']}"
            st.markdown(dong)
            with st.container(border=True):
                c.ve_vet(cuoi["vet"], True)
            if len(tin_bot) > 1:
                # chỉ vẽ các bước của MỘT tin được chọn (vẽ hết mọi tin cũ làm app chậm dần khi chat dài)
                with st.expander(f"Xem các bước của tin trước ({len(tin_bot) - 1})"):
                    cu = list(reversed(tin_bot[:-1]))
                    def _nhan(i):
                        tom = cu[i]["noi_dung"].replace("\n", " ").replace("*", "")
                        return tom[:60] + ("…" if len(tom) > 60 else "")
                    chon = st.selectbox("Chọn tin trả lời", range(len(cu)), format_func=_nhan,
                                        key=f"dt_chon_vet_{c.ma}", label_visibility="collapsed")
                    if chon is not None and chon < len(cu):
                        c.ve_vet(cu[chon]["vet"])
        else:
            st.info("Gửi một câu hỏi trên điện thoại để xem từng bước xử lý: ý định, tham số, hàm được gọi, kết quả, kiểm tra tự động.")
    else:
        st.info("Đang tắt Chế độ minh bạch (thanh bên).")

    with st.expander("📁 Gửi file ghi âm có sẵn (dùng khi phòng thi ồn)"):
        f = st.file_uploader("Chọn file .wav hoặc .mp3", type=["wav", "mp3", "ogg", "flac", "m4a", "aac"],
                             key=f"dt_file_{c.ma}")
        if f is not None and st.button("Gửi tin thoại này", key=f"dt_gui_file_{c.ma}"):
            st.session_state.am_thanh_da_xu_ly.discard(hashlib.sha1(f.getvalue()).hexdigest())
            c.xu_ly_am_thanh(f.getvalue(), f.name)
            _chay_lai()
