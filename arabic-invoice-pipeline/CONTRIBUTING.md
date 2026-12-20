# Contributing

1. No third-party runtime dependencies — standard library only.
2. Every parser change needs a test in `tests/test_invoice_pipeline.py`
   and, for a new invoice shape, a sample under `examples/`.
3. Validation must report mismatches, never silently correct amounts.
4. Run `python3 run_tests.py` (or `pytest`) before opening a PR.
