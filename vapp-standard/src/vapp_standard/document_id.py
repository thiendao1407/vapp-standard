from __future__ import annotations
import re
from typing import Optional
from enum import Enum

# Bước 1: lọc theo regex và lấy chuỗi đầu tiên
# - 3–20 ký tự chữ hoặc số
# - loại bỏ chuỗi toàn ký tự lặp cùng 1 ký tự (vd "000000", "AAAAA")
_TOKEN_PATTERN = re.compile(r"(?!([A-Za-z0-9])\1+$)[A-Za-z0-9]{3,20}")

class IdType(Enum):
    CCCD = "CCCD"       # Căn cước/CMND VN
    ID = "ID"           # Giấy tờ tùy thân khác (VN xem như CMND cũ)
    PASSPORT = "PASSPORT"

# PASSPORT VN: 1 chữ cái IN HOA + 7 chữ số (tổng 8)
_VN_PASSPORT_PATTERN = re.compile(r"^[A-Z][0-9]{7}$")

def _first_token(s: str) -> Optional[str]:
    if not s:
        return None
    m = _TOKEN_PATTERN.search(s)
    return m.group(0) if m else None

def _digits_only(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())

def _normalize_vn_cccd(token: str) -> Optional[str]:
    """
    CCCD/CMND Việt Nam:
      - chỉ lấy chữ số
      - hợp lệ nếu độ dài 12 (CCCD mới) hoặc 9 (CMND cũ)
    """
    digits = _digits_only(token)
    if len(digits) in (9, 12):
        return digits
    return None

def _normalize_vn_passport(token: str) -> Optional[str]:
    """
    Hộ chiếu Việt Nam:
      - dạng: 1 chữ cái IN HOA + 7 số (tổng 8)
    """
    canon = token.upper()
    return canon if _VN_PASSPORT_PATTERN.match(canon) else None

def normalize_document_id(id_number: Optional[str], country_code: str, id_type: str) -> Optional[str]:
    """
    Chuẩn hóa mã định danh theo quốc gia & loại giấy tờ.

    Tham số:
      - id_number: chuỗi đầu vào bất kỳ
      - country_code: mã quốc gia ISO-2, ví dụ 'VN'
      - id_type: 'CCCD' / 'ID' / 'PASSPORT' (không phân biệt hoa thường)

    Quy trình:
      B1) Lọc chuỗi đầu tiên theo re: (?!([A-Za-z0-9])\\1+$)[A-Za-z0-9]{3,20}
      B2) Nếu VN & (CCCD/ID): chỉ giữ chữ số, dài 9 hoặc 12 → trả về
          Nếu VN & PASSPORT: 1 chữ cái (A-Z) + 7 số → trả về (in hoa)
          Ngược lại: trả về token đã lọc (IN HOA) để bạn tự xử lý thêm (fallback an toàn)
    Trả về: chuỗi chuẩn hóa hoặc None nếu không hợp lệ.
    """
    if not id_number:
        return None

    token = _first_token(id_number)
    if not token:
        return None

    ttype = id_type.strip().upper() if id_type else ""
    cc = country_code.strip().upper() if country_code else ""

    if cc == "VN":
        if ttype in {IdType.CCCD.value, IdType.ID.value}:
            return _normalize_vn_cccd(token)
        if ttype == IdType.PASSPORT.value:
            return _normalize_vn_passport(token)
        # Nếu loại không xác định, ưu tiên thử CCCD trước rồi Passport
        v = _normalize_vn_cccd(token)
        if v is not None:
            return v
        return _normalize_vn_passport(token)

    # Fallback cho quốc gia khác: trả về token viết hoa (đã lọc theo B1)
    return token.upper()
