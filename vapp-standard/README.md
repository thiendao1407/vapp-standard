# vapp-standard

Identity data normalization for VAPP: **Name**, **Phone number**, **Citizen ID/ID/Passport**.

* **Name**: Unicode normalization (NFKC), fix **tone mark position on the correct vowel nucleus** for Vietnamese syllables, collapse extra spaces, and title-case each word.
* **Phone number**: powered by **google libphonenumber**, detects by **ISO country code** and normalizes to **E.164 (without the leading `+`)**.
* **Citizen ID/ID/Passport**: tokenized by regex, validate/normalize **Vietnamese Citizen ID/old ID (9/12 digits)** and **Vietnamese Passport (1 uppercase letter + 7 digits)**.

**Requirements**: Python **3.9+**

## Installation

```bash
pip install vapp-standard
```

## Quick Start

### 1) Name

```python
from vapp_standard.name import normalize_name

print(normalize_name("  trầN   thị thu  hà  "))
# -> "Trần Thị Thu Hà"

print(normalize_name("  hoàNG  oà   úy  "))
# -> "Hoàng Oà Uý"
```

### 2) Phone number (E.164 without “+”)

* Params: `phone_number: str`, `country_code: Optional[str]` (ISO 3166-1 alpha-2: `"VN"`, `"US"`, `"GB"`, …).
* Result: **E.164 string without `+`** or `None` if invalid.

```python
from vapp_standard.phone import normalize_phone, is_valid_phone

print(normalize_phone("(+84) 901.234.567"))
# -> "84901234567" (VN)

print(normalize_phone("0901234567"))
# -> "84901234567"

print(normalize_phone("Call US: +1 (202) 555-0100", country_code="US"))
# -> "12025550100"

print(is_valid_phone("+843001234567"))
# -> False (invalid VN prefix)
```

### 3) Citizen ID / ID / Passport

```python
from vapp_standard.document_id import normalize_document_id

# Vietnamese Citizen ID / old ID (9 or 12 digits)
print(normalize_document_id(" 0011-2345-6789 ", country_code="VN", id_type="CCCD"))
# -> "001123456789"

print(normalize_document_id("  12-34-56789 ", country_code="VN", id_type="ID"))
# -> "123456789"

# Vietnamese Passport (1 uppercase letter + 7 digits)
print(normalize_document_id(" b1234567 ", country_code="VN", id_type="PASSPORT"))
# -> "B1234567"

# Other countries (fallback): return the filtered A–Z/0–9 token (3–20), uppercased
print(normalize_document_id(" ab-12-34 ", country_code="US", id_type="ID"))
# -> "AB1234"
```

## Details

### `vapp_standard.name`

* `normalize_name(text: Optional[str]) -> Optional[str]`

  * NFKC → fix tone position by vowel nucleus → collapse spaces → Title Case.

### `vapp_standard.phone`

* `normalize_phone(phone_number: Optional[str], country_code: Optional[str] = None) -> Optional[str]`

  * If `country_code` is provided: use `PhoneNumberMatcher(phone_number, country_code)`, return the **first** valid match whose region equals `country_code`.
  * If not provided: extract the **first phone-like chunk** via `r"[+]?(?:\d+[-\d.() ]*\d)"`, keep **one leading `+`** (if present) and digits, then parse:

    1. International (if leading `+`),
    2. `VN`,
    3. Prepend `+` (for inputs missing `+`).
  * Returns **E.164 without `+`** if valid.
* `is_valid_phone(phone_number, country_code=None) -> bool`

### `vapp_standard.document_id`

* `IdType` enum: `CCCD`, `ID`, `PASSPORT`.
* `normalize_document_id(id_number: Optional[str], country_code: Optional[str], id_type: Optional[str]) -> Optional[str]`

  * Step 1: take the **first token** matching
    `r"(?!([A-Za-z0-9])\1+$)[A-Za-z0-9]{3,20}"` (rejects tokens made of a single repeated char).
  * Step 2:

    * `VN + (CCCD|ID)`: accept **9** or **12** digits only.
    * `VN + PASSPORT`: **1 uppercase letter + 7 digits** (total 8).
    * Other countries: return the **filtered token** (uppercased) so downstream can handle custom rules.

## Package Layout

```
src/
  vapp_standard/
    __init__.py
    name.py
    phone.py
    document_id.py
tests/
  test_name.py
  test_phone.py
  test_document_id.py
pyproject.toml
README.md
```

## Testing

```bash
pip install -e .[test] pytest
pytest -q
```

## License

MIT

---
