import pathlib

p = pathlib.Path("matcher.py")
src = p.read_text(encoding="utf-8")

def swap(src, old, new):
    assert src.count(old) == 1, "patch target not found exactly once:\n" + old[:80]
    return src.replace(old, new)

# 1. helper: are two CRM accounts at the same place?
src = swap(src, "def phone_eq(a, w):",
'''def same_place(a, b):
    return (norm_street(a["billing_street"]) == norm_street(b["billing_street"])
            and a["billing_city"].lower() == b["billing_city"].lower()
            and a["billing_state"] == b["billing_state"])


def phone_eq(a, w):''')

# 2. the new proposal kind needs its "before" values recorded
src = swap(src, 'kind in ("UPDATE", "DUPLICATE", "STALE") else {}),',
                'kind in ("UPDATE", "DUPLICATE", "STALE", "CHOW_LINK") else {}),')

# 3. before calling an account "stale", look for a successor at the same address
src = swap(src,
'''        if a["parent_id"] == bell and a["account_id"] not in claimed and a["status"] != "Inactive":
            ev = ["Under the Bellhaven parent, but no website location has this address or phone"]''',
'''        if a["parent_id"] == bell and a["account_id"] not in claimed and a["status"] != "Inactive":
            succ = sorted((o for o in live if o is not a and o["parent_id"] != bell and same_place(o, a)),
                          key=lambda o: o["account_id"])
            if succ:
                n = succ[0]
                sev = ["Under the Bellhaven parent, but no website location has this address or phone",
                       f'Another company already has an account at the same address: {n["name"]} '
                       f'({n["account_id"]}, parent: {pname.get(n["parent_id"], "none")})']
                if money(a, "lifetime_revenue") > 0 and money(a, "outstanding_ar") > 0:
                    sev.append(f'revenue {money(a, "lifetime_revenue"):,.0f}, AR {money(a, "outstanding_ar"):,.0f} '
                               "-> SOP: leave this account exactly as it is, only set chow_current_account")
                    props.append(make("CHOW_LINK", a, None, {"chow_current_account": n["account_id"]}, sev, "medium"))
                else:
                    sev.append("No billing history, so it is a plain duplicate of the successor")
                    props.append(make("DUPLICATE", a, None,
                                      {"duplicate_of_account": n["account_id"], "status": "Inactive"}, sev, "medium"))
                continue
            ev = ["Under the Bellhaven parent, but no website location has this address or phone"]''')

# 4. print the new kind in the report
src = swap(src, 'for kind in ("UPDATE", "CHOW", "CREATE", "DUPLICATE", "STALE"):',
                'for kind in ("UPDATE", "CHOW", "CHOW_LINK", "CREATE", "DUPLICATE", "STALE"):')

p.write_text(src, encoding="utf-8")
print("matcher.py patched OK")
