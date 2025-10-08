"""
Vietnamese tone position normalizer.

- Xác định "nguyên âm chính" (nucleus) trong cụm nguyên âm và chuyển dấu thanh về đúng vị trí.
- Bao phủ hầu hết các trường hợp thường gặp (oa/oă/oe/uy/iê/yê/uô/ươ/uê/… và
  cụm 3 âm như oai/oay/uôi/ươi/iêu/yêu).
- Có hàm `clean_name` phục vụ chuẩn hoá tên:
  1) Chuẩn hoá Unicode (NFKC), gộp/điều chỉnh vị trí dấu
  2) Gom khoảng trắng thừa
  3) Viết hoa chữ đầu mỗi từ (Title Case)
"""

import unicodedata
from typing import List, Optional, Tuple

# Tone index: 0: (không), 1: sắc, 2: huyền, 3: hỏi, 4: ngã, 5: nặng
VOWEL_TONE_TABLE = {
    "a":  ["a", "á", "à", "ả", "ã", "ạ"],
    "ă":  ["ă", "ắ", "ằ", "ẳ", "ẵ", "ặ"],
    "â":  ["â", "ấ", "ầ", "ẩ", "ẫ", "ậ"],
    "e":  ["e", "é", "è", "ẻ", "ẽ", "ẹ"],
    "ê":  ["ê", "ế", "ề", "ể", "ễ", "ệ"],
    "i":  ["i", "í", "ì", "ỉ", "ĩ", "ị"],
    "o":  ["o", "ó", "ò", "ỏ", "õ", "ọ"],
    "ô":  ["ô", "ố", "ồ", "ổ", "ỗ", "ộ"],
    "ơ":  ["ơ", "ớ", "ờ", "ở", "ỡ", "ợ"],
    "u":  ["u", "ú", "ù", "ủ", "ũ", "ụ"],
    "ư":  ["ư", "ứ", "ừ", "ử", "ữ", "ự"],
    "y":  ["y", "ý", "ỳ", "ỷ", "ỹ", "ỵ"],
}

# Gom một số chuỗi lỗi nhập liệu phổ biến
PRE_NORMALIZE = {
    # "uơ": "ươ", "Uơ": "Ươ",
    "uơu": "ươu",
    "uơng": "ương",
}

TONE_NONE, TONE_SAC, TONE_HUYEN, TONE_HOI, TONE_NGA, TONE_NANG = range(6)
VN_VOWELS_ALL = "".join("".join(arr) for arr in VOWEL_TONE_TABLE.values())


def _detect_vowel_type(ch: str) -> Tuple[Optional[str], Optional[int]]:
    """Trả về (base_vowel, tone_idx) nếu ch là nguyên âm TV; ngược lại (None, None)."""
    for base, variants in VOWEL_TONE_TABLE.items():
        if ch in variants:
            return base, variants.index(ch)
    return None, None


def _strip_tone(ch: str) -> Tuple[str, Optional[int]]:
    """Bỏ dấu thanh khỏi ký tự nguyên âm, trả về (base_char_không_dấu, tone_idx|None)."""
    base, tone = _detect_vowel_type(ch)
    if base is None:
        return ch, None
    return VOWEL_TONE_TABLE[base][0], tone


def _apply_tone(base: str, tone: int) -> str:
    """Áp tone (0..5) lên nguyên âm base (không dấu), giữ nguyên hoa/thường của base."""
    for key, variants in VOWEL_TONE_TABLE.items():
        if base.lower() == variants[0]:
            out = variants[tone]
            return out.upper() if base.isupper() else out
    return base


def _choose_nucleus(vseq: List[Tuple[str, str, Optional[int]]]) -> int:
    """
    Chọn index 'nucleus' (nguyên âm chính) trong cụm nguyên âm.
    vseq: list (orig_char, base_vowel_no_tone, tone_idx) – chỉ nguyên âm đã strip tone.
    """
    bases = "".join(b for (_, b, _) in vseq)

    # 1) Ưu tiên ê/ơ/ô/â/ă làm hạt nhân nếu có
    for special in ("ê", "ơ", "ô", "â", "ă"):
        idxs = [i for i, (_, b, _) in enumerate(vseq) if b == special]
        if idxs:
            return idxs[-1]

    # 2) 2 âm đặt dấu lên âm sau
    if bases in {"oa", "oe", "uy"} and len(vseq) == 2:
        return 1

    # 3) Mặc định
    if len(vseq) == 1:
        return 0
    if len(vseq) == 2:
        return 0
    if len(vseq) == 3: 
        return 1
    return 1


def _split_syllable(s: str) -> List[Tuple[str, str]]:
    """
    Tách chuỗi thành các phần:
      - ('V', cụm nguyên âm liên tiếp)
      - ('C', cụm không phải nguyên âm)
    (Đủ để chuẩn hoá dấu; không nhằm tách âm tiết hoàn hảo.)
    """
    parts: List[Tuple[str, str]] = []
    i, n = 0, len(s)
    while i < n:
        if s[i] in VN_VOWELS_ALL:
            j = i + 1
            while j < n and s[j] in VN_VOWELS_ALL:
                j += 1
            parts.append(("V", s[i:j]))
            i = j
        else:
            j = i + 1
            while j < n and s[j] not in VN_VOWELS_ALL:
                j += 1
            parts.append(("C", s[i:j]))
            i = j
    return parts


def _retone_vowel_cluster(cluster: str) -> str:
    """Nhận cụm nguyên âm (có thể đang mang dấu sai), trả về cụm với dấu đặt đúng."""
    # 1) Tiền xử lý một số lỗi nhập phổ biến
    for k, v in PRE_NORMALIZE.items():
        cluster = cluster.replace(k, v)

    # 2) Bóc dấu từng ký tự, gom tone đầu tiên bắt gặp
    vseq: List[Tuple[str, str, Optional[int]]] = []
    carrying_tone: Optional[int] = None
    for ch in cluster:
        base, tone = _strip_tone(ch)
        if carrying_tone is None and tone is not None and tone != TONE_NONE:
            carrying_tone = tone
        vseq.append((ch, base, tone))

    if carrying_tone is None:
        return cluster

    # 3) Chọn nucleus, gắn lại tone đúng vị trí
    nucleus_idx = _choose_nucleus(vseq)
    out_chars: List[str] = []
    for idx, (_orig, base, _tone) in enumerate(vseq):
        out_chars.append(_apply_tone(base, carrying_tone if idx == nucleus_idx else TONE_NONE))
    return "".join(out_chars)


def _normalize_unicode(text: str) -> str:
    """Chuẩn hoá Unicode về NFKC để gom các dạng tương đương hình thái."""
    return unicodedata.normalize("NFKC", text)


def _collapse_spaces(text: str) -> str:
    """Xoá khoảng trắng thừa, chỉ để duy nhất 1 dấu cách giữa các từ."""
    return " ".join(text.split())


def fix_vietnamese_tone_positions(text: str) -> str:
    """
    Public: NFKC và sửa vị trí dấu thanh theo nucleus.
    """
    if not text:
        return text
    text = _normalize_unicode(text)
    parts = _split_syllable(text)
    out: List[str] = []
    for kind, chunk in parts:
        out.append(_retone_vowel_cluster(chunk) if kind == "V" else chunk)
    return "".join(out)


def normalize_name(text: Optional[str]) -> Optional[str]:
    """
    Public: Chuẩn hoá tên:
      1) NFKC và chuẩn hóa vị trí dấu
      2) Gom khoảng trắng thừa
      3) Title Case
    """
    if text is None:
        return None
    s = fix_vietnamese_tone_positions(text)
    s = _collapse_spaces(s)
    s = s.title()
    return s
