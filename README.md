# Arabic Invoice Pipeline

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-green)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![Tests](https://img.shields.io/badge/tests-15%20passing-brightgreen)

Turn OCR text from an Arabic invoice into **structured, arithmetic-validated
JSON** — with mismatches reported as explicit warnings, never silently
"corrected".

Built by **Ammar Studio** — AI engineering student, Egypt.
[LinkedIn](https://www.linkedin.com/in/ammar-abdelfttah-4279b0325/) ·
[GitHub](https://github.com/marbdalftah72-spec)

---

## Why

Arabic invoices are a hard parsing target: Arabic-Indic digits (٢ × ٤٥٠٫٠٠),
Arabic decimal/thousands separators (٫ ٬), diacritics, tatweel, mixed
Arabic/English labels, and currency words that overlap (ريال عماني is OMR,
not SAR). Generic regex scrapers extract numbers but never check whether the
invoice adds up. This pipeline does both, in pure standard-library Python:
no network calls, no third-party dependencies.

## Pipeline

```
OCR text (any engine) ──► normalize ──► extract fields + line items
   or image (Tesseract)     digits,        labels (Arabic + English),
                            separators,    currency, vendor, VAT rate
                            diacritics            │
                                                  ▼
                              validate ──► JSON / CSV + warnings
                              3 arithmetic checks, reported not fudged
```

## Quick start

```bash
git clone https://github.com/marbdalftah72-spec/arabic-invoice-pipeline.git
cd arabic-invoice-pipeline

python3 src/invoice_pipeline.py samples/sample_invoice_ocr.txt
python3 run_tests.py        # 15 tests, no pytest needed
python3 examples/demo.py    # all three worked examples
```

Input sample (`samples/sample_invoice_ocr.txt`):

```text
فاتورة مبيعات
رقم الفاتورة: INV-2026-0142
التاريخ: 2026-12-18
العملة: جنيه
خدمة تركيب ٢ × ٤٥٠٫٠٠ = ٩٠٠٫٠٠
قطعة غيار 3 × 200.00 = 600.00
المجموع الفرعي: 1,500.00
ضريبة القيمة المضافة: 210.00
الخصم: 60.00
الإجمالي المستحق: 1,650.00
```

Output (abridged):

```json
{
  "invoice_number": "INV-2026-0142",
  "date": "2026-12-18",
  "currency": "EGP",
  "vendor": null,
  "tax_rate_percent": null,
  "subtotal": "1,500.00",
  "tax": "210.00",
  "discount": "60.00",
  "total": "1,650.00",
  "items": [
    {"description": "خدمة تركيب", "quantity": "2", "unit_price": "450.00",
     "amount": "900.00", "amount_matches": true}
  ],
  "checks": {
    "items_sum_matches_subtotal": true,
    "total_matches_subtotal_tax_discount": true,
    "all_line_amounts_match": true
  },
  "warnings": []
}
```

## CLI

```bash
python3 src/invoice_pipeline.py invoice.txt            # JSON to stdout
cat invoice.txt | python3 src/invoice_pipeline.py -    # stdin
python3 src/invoice_pipeline.py invoice.txt --compact  # one-line JSON
python3 src/invoice_pipeline.py invoice.txt --csv      # line items as CSV
python3 src/invoice_pipeline.py invoice.txt -o out.json
python3 src/invoice_pipeline.py invoice.txt --strict   # exit 2 on any warning
python3 src/invoice_pipeline.py scan.png               # image via Tesseract (ara+eng)
```

`--strict` makes the tool usable as a gate in an accounting import job:
a mismatched or incomplete invoice fails the step instead of entering the
ledger quietly.

## Library API

```python
import sys; sys.path.insert(0, "src")
from invoice_pipeline import parse_invoice, to_json, items_to_csv, normalize

invoice = parse_invoice(ocr_text)   # -> Invoice dataclass
print(invoice.total, invoice.currency, invoice.warnings)
print(to_json(invoice))             # pretty JSON (compact=True for one line)
print(items_to_csv(invoice))        # spreadsheet-ready line items
```

## What it extracts

| Field | Arabic labels | English labels |
|---|---|---|
| `invoice_number` | رقم الفاتورة، فاتورة رقم | Invoice No / Number / # |
| `date` | التاريخ، تاريخ الإصدار | Date (`YYYY-MM-DD` or `DD/MM/YYYY`) |
| `vendor` | البائع، المورد، الشركة | Vendor, Seller |
| `currency` | جنيه EGP · ريال SAR · درهم AED · ريال عماني OMR · ريال قطري QAR · دينار كويتي KWD · دولار USD | ISO codes / `$` |
| `subtotal` | المجموع الفرعي، الإجمالي قبل الضريبة | Subtotal |
| `tax` + `tax_rate_percent` | ضريبة القيمة المضافة 15%، الضريبة | VAT / Tax, with `%` rate |
| `discount` | الخصم | Discount |
| `total` | الإجمالي المستحق، المبلغ الإجمالي، الإجمالي | Total (never the "total" inside "Subtotal") |
| `items[]` | `الوصف الكمية × سعر الوحدة = المبلغ` | `description qty x/* unit = amount` |

Normalization first: Arabic-Indic (٠-٩) and Eastern (۰-۹) digits, Arabic
decimal ٫ and thousands ٬ separators, diacritics and tatweel stripped,
NFKC unicode folding. Amounts are compared with `Decimal`, tolerance 0.01 —
no float rounding surprises.

## Validation, not silent correction

Three checks, each `true` / `false` / `null` (not enough data):

1. `all_line_amounts_match` — every line: quantity × unit price = amount
2. `items_sum_matches_subtotal` — line amounts sum to the subtotal
3. `total_matches_subtotal_tax_discount` — subtotal + tax − discount = total

Missing `invoice_number` / `date` / `total` and every failed check become
entries in `warnings` (`missing:date`, `mismatch:all_line_amounts_match`, …).
See `examples/mismatched_invoice.txt` for an invoice that fails two checks.

## Examples

| File | Shows |
|---|---|
| `samples/sample_invoice_ocr.txt` | Egyptian invoice, Arabic-Indic digits |
| `examples/saudi_vat_invoice.txt` | Saudi VAT 15%, vendor extraction, SAR |
| `examples/english_labels_invoice.txt` | English labels, `*`/`x` item separators |
| `examples/mismatched_invoice.txt` | Deliberate arithmetic errors → warnings |
| `examples/demo.py` | Library usage over all examples |

## Tests

```bash
python3 run_tests.py   # dependency-free runner: 15 passed
pytest                 # same suite, if pytest is installed
```

Coverage includes normalization (digits, separators, diacritics, tatweel),
all examples end-to-end, currency disambiguation (OMR/QAR/KWD vs generic
ريال/دينار), decimal quantities, CSV/compact output, and empty-input
behavior. CI runs the suite on Python 3.10–3.12
(`.github/workflows/tests.yml`).

## Honest limits

- This is the **structuring and validation layer**, not a trained OCR model.
  Image input shells out to a locally installed Tesseract with Arabic data;
  otherwise pass OCR text from any engine.
- Line items must follow the `description qty × unit price = amount`
  pattern. Free-form layouts without it need layout-specific rules.
- One tax line and one discount line; multi-rate tax breakdowns are not
  split yet.
- OCR quality bounds everything: a misread digit surfaces as a mismatch
  warning (by design), but the pipeline will not guess the intended value.

## Roadmap

- [ ] Multi-rate tax lines and per-line tax
- [ ] Column-layout item extraction (no `×`/`=` pattern required)
- [ ] Buyer fields and tax registration number (الرقم الضريبي)
- [ ] Batch mode: folder of OCR files → one JSONL with per-file warnings

## Project layout

```
src/invoice_pipeline.py       parser, validator, CLI (single module, stdlib only)
samples/                      Egyptian sample invoice
examples/                     Saudi / English / mismatched invoices + demo.py
tests/test_invoice_pipeline.py
run_tests.py                  dependency-free test runner
pyproject.toml · CHANGELOG.md · CONTRIBUTING.md
```

## ملخص بالعربية

أداة بتحوّل نص OCR من فاتورة عربية إلى JSON منظم ومتحقق حسابيًا: بتطبّع
الأرقام العربية والفواصل والتشكيل، وتستخرج رقم الفاتورة والتاريخ والبائع
والعملة والبنود والضريبة والخصم والإجمالي، وبعدين تتحقق من ثلاث معادلات
(البنود، المجموع الفرعي، الإجمالي) وأي اختلاف بيظهر كتحذير صريح بدل ما
يتصلح في صمت. بدون أي مكتبات خارجية.

## License

MIT — see [LICENSE](LICENSE).


## 🖼️ Project Snapshot

<p align="center"><img src="https://capsule-render.vercel.app/api?type=waving&color=0:11998e,100:38ef7d&height=160&section=header&text=Arabic%20Invoice%20Pipeline&fontSize=36&fontColor=ffffff&animation=fadeIn" alt="Arabic Invoice Pipeline cover" width="100%"/></p>

<p align="center"><a href="https://github.com/marbdalftah72-spec/arabic-invoice-pipeline"><img src="https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=arabic-invoice-pipeline&theme=tokyonight&hide_border=true" alt="Arabic Invoice Pipeline card"/></a></p>

<p align="center"><a href="https://marbdalftah72-spec.github.io/portfolio/">🌐 Portfolio</a> · <a href="https://github.com/marbdalftah72-spec">GitHub Profile</a></p>
