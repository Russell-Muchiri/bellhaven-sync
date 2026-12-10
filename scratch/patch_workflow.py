import pathlib
p = pathlib.Path(".github/workflows/daily-sync.yml")
src = p.read_text(encoding="utf-8")
if "pytest" in src:
    raise SystemExit("already added, nothing done")
old = "run: pip install requests beautifulsoup4"
assert src.count(old) == 1, "install line not found exactly once"
src = src.replace(old, "run: pip install requests beautifulsoup4 pytest")
old2 = "      - name: Restore the decision ledger"
assert src.count(old2) == 1, "restore step not found exactly once"
src = src.replace(old2, "      - name: Run the safety tests (stop here if the SOP or re-run rules broke)\n        run: python -m pytest\n" + old2)
p.write_text(src, encoding="utf-8")
print("workflow updated")
