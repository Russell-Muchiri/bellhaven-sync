import pathlib

p = pathlib.Path("matcher.py")
src = p.read_text(encoding="utf-8")
if "JOINED_BELLHAVEN" in src:
    raise SystemExit("already patched, nothing done")


def swap(src, old, new):
    assert src.count(old) == 1, "patch target not found exactly once:\n" + old
    return src.replace(old, new)


# 1. config: companies the website's About page says joined Bellhaven
src = swap(src, 'BELL_NAME = "Bellhaven Senior Living (Parent Account)"',
'''BELL_NAME = "Bellhaven Senior Living (Parent Account)"
# Source: Bellhaven website, About page. 2025: Harborview family joined. 2026: select Cedar Trail communities.
JOINED_BELLHAVEN = {"Harborview Care Group (Parent Account)", "Cedar Trail Communities (Parent Account)"}''')

# 2. turn those names into account ids for this run
src = swap(src, 'bell = next(a["account_id"] for a in crm if a["name"] == BELL_NAME)',
'''bell = next(a["account_id"] for a in crm if a["name"] == BELL_NAME)
    joined = {a["account_id"] for a in crm if a["name"] in JOINED_BELLHAVEN}''')

# 3. new tie-breaker, placed after "already under Bellhaven"
src = swap(src, 'group = sorted(group, key=lambda a: (not phone_eq(a, w), a["parent_id"] != bell,',
                'group = sorted(group, key=lambda a: (not phone_eq(a, w), a["parent_id"] != bell, a["parent_id"] not in joined,')

# 4. say so in the evidence
src = swap(src, 'else "it is already under Bellhaven (least change)" if s["parent_id"] == bell',
'''else "it is already under Bellhaven (least change)" if s["parent_id"] == bell
                      else "its parent company joined Bellhaven (About page)" if s["parent_id"] in joined''')

p.write_text(src, encoding="utf-8")
print("matcher.py patched OK")
