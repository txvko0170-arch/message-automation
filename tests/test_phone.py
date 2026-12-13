from omnireach.core.phone import is_valid_phone, mask_phone, normalize_phone


def test_accepts_common_iranian_formats():
    expected = "09123456789"
    for raw in (
        "09123456789",
        "+989123456789",
        "00989123456789",
        "989123456789",
        "9123456789",
        "0912 345 6789",
        "0912-345-6789",
        "۰۹۱۲۳۴۵۶۷۸۹",
        "٠٩١٢٣٤٥٦٧٨٩",
    ):
        assert normalize_phone(raw) == expected, raw


def test_rejects_invalid_numbers():
    for raw in ("", "123", "0812345678", "0912345678", "099912345678x", "abc", "04012345678"):
        assert normalize_phone(raw) is None, raw
    assert not is_valid_phone("12345")


def test_mask_keeps_edges():
    assert mask_phone("09123456789") == "0912***6789"
