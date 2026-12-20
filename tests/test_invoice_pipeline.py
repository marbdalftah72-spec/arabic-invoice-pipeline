import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from invoice_pipeline import normalize, parse_invoice

SAMPLE = (Path(__file__).parents[1] / "samples" / "sample_invoice_ocr.txt").read_text(encoding="utf-8")


def test_arabic_digits_and_separators_normalize():
    assert normalize("٩٠٠٫٠٠") == "900.00"


def test_sample_fields():
    inv = parse_invoice(SAMPLE)
    assert inv.invoice_number == "INV-2026-0142"
    assert inv.date == "2026-12-18"
    assert inv.currency == "EGP"
    assert inv.total == "1,650.00"
    assert len(inv.items) == 2


def test_arithmetic_checks_pass():
    inv = parse_invoice(SAMPLE)
    assert inv.checks == {
        "items_sum_matches_subtotal": True,
        "total_matches_subtotal_tax_discount": True,
        "all_line_amounts_match": True,
    }
    assert inv.warnings == []


def test_mismatch_is_flagged_not_hidden():
    inv = parse_invoice(SAMPLE.replace("1,650.00", "1,700.00"))
    assert inv.checks["total_matches_subtotal_tax_discount"] is False
    assert "mismatch:total_matches_subtotal_tax_discount" in inv.warnings


def test_missing_fields_warn():
    inv = parse_invoice("الإجمالي: 100")
    assert "missing:invoice_number" in inv.warnings
    assert "missing:date" in inv.warnings


def _example(name):
    return (Path(__file__).parents[1] / "examples" / name).read_text(encoding="utf-8")


def test_saudi_vat_example():
    inv = parse_invoice(_example("saudi_vat_invoice.txt"))
    assert inv.currency == "SAR"
    assert inv.tax_rate_percent == "15"
    assert inv.vendor == "شركة النور للتقنية"
    assert inv.total == "1,725.00"
    assert inv.warnings == []


def test_english_labels_example():
    inv = parse_invoice(_example("english_labels_invoice.txt"))
    assert inv.invoice_number == "EN-42"
    assert inv.vendor == "NileCraft Studio"
    assert inv.tax_rate_percent == "14"
    assert len(inv.items) == 2
    assert inv.warnings == []


def test_mismatched_example_flags_everything():
    inv = parse_invoice(_example("mismatched_invoice.txt"))
    assert inv.currency == "AED"
    assert inv.checks["all_line_amounts_match"] is False
    assert inv.checks["total_matches_subtotal_tax_discount"] is False
    assert len(inv.warnings) == 2


def test_specific_currency_beats_generic_riyal():
    assert parse_invoice("الإجمالي: 10 ريال عماني").currency == "OMR"
    assert parse_invoice("الإجمالي: 10 ريال قطري").currency == "QAR"
    assert parse_invoice("الإجمالي: 10 دينار كويتي").currency == "KWD"


def test_diacritics_and_tatweel_normalize():
    assert normalize("الفَاتُورَة") == "الفاتورة"
    assert normalize("فاتـــورة") == "فاتورة"


def test_eastern_arabic_digits_normalize():
    assert normalize("۱۲۳") == "123"


def test_decimal_quantity_line():
    inv = parse_invoice("رقم الفاتورة: Q1\nالتاريخ: 2026-01-01\n"
                        "قماش 2.5 × 40.00 = 100.00\nالإجمالي: 100.00")
    assert inv.items[0].amount_matches is True


def test_items_to_csv():
    from invoice_pipeline import items_to_csv
    csv_text = items_to_csv(parse_invoice(SAMPLE))
    lines = csv_text.strip().splitlines()
    assert lines[0] == "description,quantity,unit_price,amount,amount_matches"
    assert len(lines) == 3
    assert lines[1].endswith(",true")


def test_compact_json_is_one_line():
    import json
    from invoice_pipeline import to_json
    out = to_json(parse_invoice(SAMPLE), compact=True)
    assert "\n" not in out
    assert json.loads(out)["currency"] == "EGP"


def test_empty_input_warns_not_crashes():
    inv = parse_invoice("")
    assert inv.items == []
    assert set(inv.warnings) == {"missing:invoice_number", "missing:date", "missing:total"}
    assert all(v is None for v in inv.checks.values())
