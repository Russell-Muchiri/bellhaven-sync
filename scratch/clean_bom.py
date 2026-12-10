"""Removes the invisible BOM that Windows PowerShell 5 adds with Set-Content -Encoding utf8. Safe to run twice."""
import pathlib
BOM = b"\xef\xbb\xbf"
files = list(pathlib.Path(".").glob("*.py")) + list(pathlib.Path("tests").glob("*.py"))
files += [pathlib.Path(".gitignore"), pathlib.Path("pytest.ini"), pathlib.Path(".github/workflows/daily-sync.yml")]
cleaned = 0
for f in files:
    if f.exists() and f.read_bytes().startswith(BOM):
        f.write_bytes(f.read_bytes()[len(BOM):])
        print("removed BOM from", f)
        cleaned += 1
print("done:", cleaned, "file(s) cleaned")
