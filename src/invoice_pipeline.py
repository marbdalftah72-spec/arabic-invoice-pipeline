"""Arabic invoice OCR-text pipeline.

Input is OCR text (from any OCR engine) or an image when Tesseract with
Arabic data is installed locally. Output is structured, validated JSON.
No network, no third-party dependencies.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unicodedata
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
DIACRITICS = re.compile(r"[\u064b-\u0652\u0640]")
NUMBER = r"[0-9][0-9,]*(?:\.[0-9]{1,3})?"


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(ARABIC_DIGITS)
    text = DIACRITICS.sub("", text)
    text = text.replace("٫", ".").replace("٬", ",").replace("،", ",")
    text = re.sub(r"[ \t]+", " ", text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def money(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    try:
        return Decimal(raw.replace(",", ""))
    except InvalidOperation:
        return None


@dataclass
class LineItem:
    description: str
    quantity: str
    unit_price: str
    amount: str
    amount_matches: bool


@dataclass
class Invoice:
    invoice_number: str | None = None
    date: str | None = None
    currency: str | None = None
    vendor: str | None = None
    tax_rate_percent: str | None = None
    subtotal: str | None = None
    tax: str | None = None
    discount: str | None = None
    total: str | None = None
    items: list[LineItem] = field(default_factory=list)
    checks: dict[str, bool | None] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


LABELS = {
    "invoice_number": r"(?:رقم\s*الفاتورة|فاتورة\s*رقم|invoice\s*(?:no|number|#))\s*[:\-]?\s*([A-Za-z0-9\-/]+)",
    "date": r"(?:التاريخ|تاريخ\s*الإصدار|date)\s*[:\-]?\s*([0-9]{4}[-/][0-9]{1,2}[-/][0-9]{1,2}|[0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{4})",
    "subtotal": rf"(?:المجموع\s*الفرعي|الإجمالي\s*قبل\s*الضريبة|subtotal)\s*[:\-]?\s*({NUMBER})",
    "tax": rf"(?:ضريبة\s*القيمة\s*المضافة|الضريبة|vat|tax)\s*(?:[0-9]+%)?\s*[:\-]?\s*({NUMBER})",
    "vendor": r"(?:البائع|المورد|الشركة|vendor|seller)\s*[:\-]\s*(.+)",
    "discount": rf"(?:الخصم|discount)\s*[:\-]?\s*({NUMBER})",
    "total": rf"(?:الإجمالي\s*المستحق|المبلغ\s*الإجمالي|الإجمالي|(?<![A-Za-z])total)\s*[:\-]?\s*({NUMBER})",
}
ITEM = re.compile(rf"^(.+?)\s+({NUMBER})\s*[x×✕*]\s*({NUMBER})\s*=\s*({NUMBER})$", re.IGNORECASE)


def parse_invoice(ocr_text: str) -> Invoice:
    text = normalize(ocr_text)
    inv = Invoice()
    for name, pattern in LABELS.items():
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            setattr(inv, name, match.group(1))
    # Specific markers first: generic "ريال"/"دينار" alone is ambiguous.
    for code, pattern in (
        ("OMR", r"ريال\s*عماني|OMR"), ("QAR", r"ريال\s*قطري|QAR"),
        ("KWD", r"دينار\s*كويتي|KWD"), ("EGP", r"جنيه|ج\.م|EGP"),
        ("SAR", r"ريال|ر\.س|SAR"), ("AED", r"درهم|AED"),
        ("USD", r"دولار|USD|\$"),
    ):
        if re.search(pattern, text, re.IGNORECASE):
            inv.currency = code
            break
    rate = re.search(r"(?:ضريبة|vat|tax)[^\n%]{0,30}?([0-9]+(?:\.[0-9]+)?)\s*%", text, re.IGNORECASE)
    if rate:
        inv.tax_rate_percent = rate.group(1)
    if inv.vendor:
        inv.vendor = inv.vendor.strip()

    for line in text.splitlines():
        match = ITEM.match(line)
        if not match:
            continue
        desc, qty, unit, amount = match.groups()
        expected = money(qty) * money(unit)
        inv.items.append(LineItem(desc.strip(), qty, unit, amount,
                                  abs(expected - money(amount)) <= Decimal("0.01")))

    subtotal, tax = money(inv.subtotal), money(inv.tax) or Decimal("0")
    discount, total = money(inv.discount) or Decimal("0"), money(inv.total)
    items_sum = sum((money(i.amount) for i in inv.items), Decimal("0")) if inv.items else None
    inv.checks["items_sum_matches_subtotal"] = (
        None if items_sum is None or subtotal is None
        else abs(items_sum - subtotal) <= Decimal("0.01"))
    inv.checks["total_matches_subtotal_tax_discount"] = (
        None if subtotal is None or total is None
        else abs((subtotal + tax - discount) - total) <= Decimal("0.01"))
    inv.checks["all_line_amounts_match"] = (
        None if not inv.items else all(i.amount_matches for i in inv.items))
    for name in ("invoice_number", "date", "total"):
        if getattr(inv, name) is None:
            inv.warnings.append(f"missing:{name}")
    for name, ok in inv.checks.items():
        if ok is False:
            inv.warnings.append(f"mismatch:{name}")
    return inv


def ocr_image(path: str | Path, lang: str = "ara+eng") -> str:
    exe = shutil.which("tesseract")
    if not exe:
        raise RuntimeError("Tesseract is not installed; pass OCR text instead.")
    done = subprocess.run([exe, str(path), "stdout", "-l", lang],
                          capture_output=True, text=True, timeout=120, check=False)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip() or "OCR failed")
    return done.stdout


def to_json(inv: Invoice, *, compact: bool = False) -> str:
    if compact:
        return json.dumps(asdict(inv), ensure_ascii=False, separators=(",", ":"))
    return json.dumps(asdict(inv), ensure_ascii=False, indent=2)


def items_to_csv(inv: Invoice) -> str:
    """Line items as CSV (header + one row per item), for spreadsheets."""
    import csv
    import io

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["description", "quantity", "unit_price", "amount", "amount_matches"])
    for item in inv.items:
        writer.writerow([item.description, item.quantity, item.unit_price,
                         item.amount, str(item.amount_matches).lower()])
    return buf.getvalue()


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="Parse Arabic invoice OCR text into validated JSON.")
    parser.add_argument("input", help="OCR .txt file, image (needs Tesseract), or - for stdin")
    parser.add_argument("-o", "--output", help="write output to this file instead of stdout")
    parser.add_argument("--compact", action="store_true", help="compact one-line JSON")
    parser.add_argument("--csv", action="store_true", help="output line items as CSV instead of JSON")
    parser.add_argument("--strict", action="store_true",
                        help="exit 2 when any warning (missing/mismatch) is present")
    args = parser.parse_args()
    if args.input == "-":
        text = sys.stdin.read()
    else:
        path = Path(args.input)
        text = path.read_text(encoding="utf-8") if path.suffix.lower() == ".txt" else ocr_image(path)
    invoice = parse_invoice(text)
    output = items_to_csv(invoice) if args.csv else to_json(invoice, compact=args.compact)
    if args.output:
        Path(args.output).write_text(output if output.endswith("\n") else output + "\n",
                                     encoding="utf-8")
    else:
        print(output, end="" if output.endswith("\n") else "\n")
    if args.strict and invoice.warnings:
        print("warnings: " + ", ".join(invoice.warnings), file=sys.stderr)
        raise SystemExit(2)
