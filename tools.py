"""CSV tools preserved from the learner's last V2 notebook definitions.

Only this observed flat-sales schema is supported. Commas in Thanh tien are
thousands separators here; this is not a general CSV/Excel money parser.
"""
import re
import unicodedata
from decimal import Decimal

import pandas as pd


def chuan_hoa_cau_hoi(text):
    text = unicodedata.normalize("NFC", text)
    text = re.sub(
        r"\bhqua\b", "hôm qua", text,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", text).strip()


def khoa_ten(text):
    text = unicodedata.normalize(
        "NFD", str(text).casefold().replace("đ", "d")
    )
    text = "".join(
        c for c in text if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def loc_dong_hop_le(bang, ngay, trang_thai_hop_le):
    ngay = pd.Timestamp(ngay).normalize()

    ngay_ban = pd.to_datetime(
        bang["Ngày tháng"],
        format="%d thg %m %Y",
        errors="raise",
    )

    if ngay_ban.empty or not (
        ngay_ban.min() <= ngay <= ngay_ban.max()
    ):
        raise ValueError("Ngày hỏi nằm ngoài khoảng dữ liệu.")

    dieu_kien = (
        ngay_ban.eq(ngay)
        & bang["Kết quả"].isin(trang_thai_hop_le)
    )

    return bang.loc[dieu_kien].copy()


def dem_don_theo_ngay(bang, ngay, trang_thai_hop_le):
    dong = loc_dong_hop_le(bang, ngay, trang_thai_hop_le)
    return int(dong["Mã hóa đơn"].nunique())


def doanh_thu_theo_ngay(bang, ngay, trang_thai_hop_le):
    dong = loc_dong_hop_le(bang, ngay, trang_thai_hop_le)

    # Trong file này, dấu phẩy phân cách hàng nghìn.
    tong = sum(
        (
            Decimal(str(tien).replace(",", ""))
            for tien in dong["Thanh tien"]
        ),
        Decimal("0"),
    )

    if not tong.is_finite():
        raise ValueError("Thành tiền chứa giá trị không hữu hạn.")

    return int(tong) if tong == tong.to_integral_value() else float(tong)


def doanh_thu_theo_thang(
    bang, nam, thang, trang_thai_hop_le, san_pham=None
):
    if (
        type(nam) is not int
        or type(thang) is not int
        or not 1 <= thang <= 12
    ):
        raise ValueError("Năm/tháng không hợp lệ.")

    bat_dau = pd.Timestamp(year=nam, month=thang, day=1)
    ket_thuc = bat_dau + pd.offsets.MonthEnd(0)

    ngay_ban = pd.to_datetime(
        bang["Ngày tháng"],
        format="%d thg %m %Y",
        errors="raise",
    )

    if (
        ngay_ban.empty
        or ket_thuc < ngay_ban.min()
        or bat_dau > ngay_ban.max()
    ):
        raise ValueError("Cả tháng nằm ngoài dữ liệu.")

    dieu_kien = (
        ngay_ban.between(bat_dau, ket_thuc, inclusive="both")
        & bang["Kết quả"].isin(trang_thai_hop_le)
    )

    if san_pham is not None:
        khoa_hang = bang["Nội dung"].map(khoa_ten)
        khoa_can_tim = khoa_ten(san_pham)

        if not khoa_can_tim or not khoa_hang.eq(khoa_can_tim).any():
            raise ValueError("Không xác định được sản phẩm.")

        dieu_kien &= khoa_hang.eq(khoa_can_tim)

    tong = sum(
        (
            Decimal(str(tien).replace(",", ""))
            for tien in bang.loc[dieu_kien, "Thanh tien"]
        ),
        Decimal("0"),
    )

    if not tong.is_finite():
        raise ValueError("Thành tiền không hữu hạn.")

    return int(tong) if tong == tong.to_integral_value() else float(tong)
