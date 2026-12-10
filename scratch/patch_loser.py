import pathlib
p = pathlib.Path("matcher.py")
src = p.read_text(encoding="utf-8")
old = '''            if money(l, "lifetime_revenue") > 0 and money(l, "outstanding_ar") > 0:
                lev.append("WARNING: this account has billing history, reviewer must confirm")
            props.append(make("DUPLICATE", l, w,
                              {"duplicate_of_account": s["account_id"], "status": "Inactive"},
                              lev, "medium"))'''
new = '''            if money(l, "lifetime_revenue") > 0 and money(l, "outstanding_ar") > 0:
                lev.append("SOP: billing history, leave this account exactly as it is, "
                           "only set chow_current_account")
                props.append(make("CHOW_LINK", l, w, {"chow_current_account": s["account_id"]},
                                  lev, "medium"))
            else:
                props.append(make("DUPLICATE", l, w,
                                  {"duplicate_of_account": s["account_id"], "status": "Inactive"},
                                  lev, "medium"))'''
assert src.count(old) == 1, "patch target not found exactly once"
p.write_text(src.replace(old, new), encoding="utf-8")
print("matcher.py patched OK")
