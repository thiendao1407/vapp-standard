from .name import normalize_name
from .phone import normalize_phone, is_valid_phone
from .document_id import normalize_document_id

__all__ = [
    "normalize_name",
    "normalize_phone", "is_valid_phone",
    "normalize_document_id"
]
