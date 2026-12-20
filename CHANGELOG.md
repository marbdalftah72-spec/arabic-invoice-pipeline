# Changelog

## 0.2.0
- Vendor and VAT-rate extraction; OMR/QAR/KWD/USD currency markers with
  specific-before-generic matching (ريال عماني is not SAR).
- CLI: stdin (`-`), `--output`, `--compact`, `--csv`, `--strict` (exit 2 on warnings).
- `items_to_csv()` and compact `to_json()` in the library API.
- Three worked examples (Saudi VAT, English labels, deliberate mismatch),
  expanded test suite, CI workflow, pyproject metadata.

## 0.1.0
- Initial pipeline: Arabic digit/separator/diacritic normalization, field and
  line-item extraction, three arithmetic checks reported as warnings.
