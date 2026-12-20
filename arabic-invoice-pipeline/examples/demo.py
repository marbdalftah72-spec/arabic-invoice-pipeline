"""Library-usage demo: python3 examples/demo.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from invoice_pipeline import items_to_csv, parse_invoice, to_json

for name in ("saudi_vat_invoice.txt", "english_labels_invoice.txt",
             "mismatched_invoice.txt"):
    text = (Path(__file__).parent / name).read_text(encoding="utf-8")
    invoice = parse_invoice(text)
    print(f"===== {name} =====")
    print(to_json(invoice))
    print(items_to_csv(invoice))
