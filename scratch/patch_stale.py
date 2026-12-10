import pathlib

p = pathlib.Path("matcher.py")
src = p.read_text(encoding="utf-8")
if 'not in ("Inactive", "Needs Review")' in src:
    raise SystemExit("already patched, nothing done")
old = 'a["account_id"] not in claimed and a["status"] != "Inactive":'
new = 'a["account_id"] not in claimed and a["status"] not in ("Inactive", "Needs Review"):'
assert src.count(old) == 1, "patch target not found exactly once"
p.write_text(src.replace(old, new), encoding="utf-8")
print("matcher.py patched OK")
