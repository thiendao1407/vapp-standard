from __future__ import annotations
from typing import Optional
import re

import phonenumbers
from phonenumbers import PhoneNumberFormat, NumberParseException


# ----- Sanitize helpers -----

# Bắt "mảnh" trông giống số điện thoại đầu tiên:
#  - Tùy chọn '+' ở đầu
#  - Sau đó là 1+ chữ số
#  - Cho phép xen kẽ -, ., (, ), khoảng trắng
#  - Kết thúc phải là chữ số
_PHONE_CHUNK_PATTERN = re.compile(r"[+]?(?:\d+[-\d.() ]*\d)")


def _extract_first_phone_like_chunk(text: str) -> str:
    """
    Lấy chuỗi đầu tiên trông giống số điện thoại:
      - Cho phép các ký tự: ()-. 0-9 và khoảng trắng
      - '+' nếu có thì phải ở đầu chuỗi match; theo sau phải là một số.
        Nếu không có '+', ký tự đầu tiên phải là số.
      - Kết thúc phải là một số.
    Ví dụ: "abc (+84) 901.234.567 xyz" -> "(+84) 901.234.567"
    """
    if text is None:
        return ""
    m = _PHONE_CHUNK_PATTERN.search(text)
    return m.group(0) if m else ""


def _sanitize_take_first_chunk(raw: str) -> str:
    """
    Từ chunk tìm được, giữ lại:
      - Duy nhất 1 '+' nếu nằm ở đầu
      - Các chữ số 0-9
    Bỏ còn lại.
    Ví dụ: "(+84) 901.234.567" -> "+84901234567"
    """
    chunk = _extract_first_phone_like_chunk(raw)
    if not chunk:
        return ""

    chunk = chunk.strip()

    out = []
    plus_kept = False
    for ch in chunk:
        if ch.isdigit():
            out.append(ch)
        elif ch == "+":
            if not out and not plus_kept:
                out.append(ch)
                plus_kept = True
        # Bỏ qua các ký tự khác
    return "".join(out)


# ----- Core helpers -----

def _is_valid(pn: phonenumbers.PhoneNumber) -> bool:
    return phonenumbers.is_possible_number(pn) and phonenumbers.is_valid_number(pn)


def _format_e164_no_plus(pn: phonenumbers.PhoneNumber) -> str:
    # "+84901234567" -> "84901234567"
    return phonenumbers.format_number(pn, PhoneNumberFormat.E164).lstrip("+")


def normalize_phone(phone_number: Optional[str], country_code: Optional[str] = None) -> Optional[str]:
    """
    Chuẩn hóa số điện thoại thành E.164 **không dấu '+'** (CountryCode + NationalNumber).

    Tham số:
      - phone_number: chuỗi đầu vào bất kỳ (có thể lẫn ký tự)
      - country_code: ISO 3166-1 alpha-2 (VD: 'VN', 'US', 'GB').
                      Nếu có, sẽ ưu tiên match theo quốc gia này.

    Điều kiện & thứ tự xử lý:
    1) Nếu cung cấp `country_code`:
       - Dùng PhoneNumberMatcher(phone_number, country_code), duyệt các match theo thứ tự xuất hiện.
       - Lấy **match đầu tiên** có region_code_for_number(pn) == country_code và hợp lệ.
       - Trả về E.164 không dấu '+'.
       - Nếu không có match hợp lệ -> trả None.

    2) Nếu KHÔNG cung cấp `country_code`:
       - Sanitize bằng regex để lấy **chunk phone-like đầu tiên**, rồi giữ lại '+' đầu và digits.
       - Nếu bắt đầu bằng '+': parse quốc tế -> hợp lệ -> trả E.164 không '+'.
       - Nếu không có '+':
           a) thử parse theo default_region='VN' (xử lý số nội địa: 090..., 091..., 03..., ...)
           b) nếu fail, thử parse với '+' + s (trường hợp người dùng nhập thiếu '+')
       - Nếu vẫn fail -> None.
    """
    if not phone_number:
        return None

    # Nhánh 1: có country_code -> PhoneNumberMatcher
    if country_code:
        try:
            for match in phonenumbers.PhoneNumberMatcher(phone_number, country_code):
                pn = match.number
                if _is_valid(pn):
                    reg = phonenumbers.region_code_for_number(pn)
                    if reg == country_code:
                        return _format_e164_no_plus(pn)
        except NumberParseException:
            return None
        return None

    # Nhánh 2: không có country_code
    s = _sanitize_take_first_chunk(phone_number)
    if not s:
        return None

    # 2.1: Đã có '+'
    if s.startswith("+"):
        try:
            pn = phonenumbers.parse(s, None)
            if _is_valid(pn):
                return _format_e164_no_plus(pn)
        except NumberParseException:
            pass
        return None

    # 2.2: Không có '+': thử default_region = 'VN'
    try:
        pn = phonenumbers.parse(s, "VN")
        if _is_valid(pn):
            return _format_e164_no_plus(pn)
    except NumberParseException:
        pass

    # 2.3: Thử thêm '+' (trường hợp số đã có mã quốc gia nhưng thiếu '+')
    try:
        pn = phonenumbers.parse("+" + s, None)
        if _is_valid(pn):
            return _format_e164_no_plus(pn)
    except NumberParseException:
        pass

    return None


def is_valid_phone(phone_number: Optional[str], country_code: Optional[str] = None) -> bool:
    """Chỉ kiểm tra hợp lệ theo logic normalize_phone (trả True/False)."""
    return normalize_phone(phone_number, country_code) is not None
