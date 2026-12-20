"""Dependency-free test runner: python3 run_tests.py"""
import tests.test_invoice_pipeline as t

names = [n for n in dir(t) if n.startswith("test_")]
for name in names:
    getattr(t, name)()
    print("PASS", name)
print(f"{len(names)} passed")
