import pathlib, subprocess, sys
p = pathlib.Path("matcher.py")
original = p.read_bytes()
old = b'money(a, "lifetime_revenue") > 0 and money(a, "outstanding_ar") > 0 else "DIRECT"'
assert original.count(old) == 1, "sop_route line not found exactly once; nothing changed"
try:
    p.write_bytes(original.replace(old, old.replace(b" and ", b" or ")))
    print("SOP BROKEN: 'and' is now 'or'. Running tests...")
    subprocess.run([sys.executable, "-m", "pytest", "--tb=no"])
finally:
    p.write_bytes(original)
    print("matcher.py restored to the original")
