import json, re, hashlib, pathlib
from difflib import SequenceMatcher

ABBR = {
    "street": "st", "avenue": "ave", "road": "rd", "lane": "ln", "drive": "dr",
    "boulevard": "blvd", "court": "ct", "place": "pl", "highway": "hwy",
    "parkway": "pkwy", "circle": "cir", "terrace": "ter", "pike": "pk",
    "north": "n", "south": "s", "east": "e", "west": "w",
    "northwest": "nw", "northeast": "ne", "southwest": "sw", "southeast": "se",
}
CARE_MAP = {
    "short-term rehabilitation & nursing": "Skilled Nursing",
    "memory support": "Memory Care",
    "assisted living": "Assisted Living",
}
BELL_NAME = "Bellhaven Senior Living (Parent Account)"
# Source: Bellhaven website, About page. 2025: Harborview family joined. 2026: select Cedar Trail communities.
JOINED_BELLHAVEN = {"Harborview Care Group (Parent Account)", "Cedar Trail Communities (Parent Account)"}
NAME_OK = 0.80          # name similarity at/above this = "same name, just spelled differently"
STALE_NOTE = "Not listed on the Bellhaven website. Verify current ownership before further outreach."


def norm_street(s):
    s = (s or "").lower().replace(".", "")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(ABBR.get(w, w) for w in s.split())


def digits(s):
    return re.sub(r"\D", "", s or "")


def name_sim(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def money(a, field):
    return float(a.get(field) or 0)


def sop_route(a):
    """The billing SOP. CHOW only when revenue history AND outstanding AR."""
    return "CHOW" if money(a, "lifetime_revenue") > 0 and money(a, "outstanding_ar") > 0 else "DIRECT"


def same_city(a, w):
    return (a["billing_city"].lower() == (w["city"] or "").lower()
            and a["billing_state"] == w["state"])


def same_street(a, w):
    return norm_street(a["billing_street"]) == norm_street(w["street"])


def same_place(a, b):
    return (norm_street(a["billing_street"]) == norm_street(b["billing_street"])
            and a["billing_city"].lower() == b["billing_city"].lower()
            and a["billing_state"] == b["billing_state"])


def phone_eq(a, w):
    return bool(digits(w["phone"])) and digits(a["phone"]) == digits(w["phone"])


def care_ok(a, w):
    return a["care_type"] in [CARE_MAP.get(o.lower(), o) for o in w["care_offerings"]]


def evidence_for(a, w):
    yn = lambda ok: "match" if ok else "DIFFERENT"
    return [
        f'street: CRM "{a["billing_street"]}" vs website "{w["street"]}" -> {yn(same_street(a, w))}',
        f'zip: CRM {a["billing_zip"]} vs website {w["zip"]} -> {yn(a["billing_zip"] == w["zip"])}',
        f'phone: CRM {a["phone"]} vs website {w["phone"]} -> {yn(phone_eq(a, w))}',
        f'care type: CRM "{a["care_type"]}" vs website {w["care_offerings"]} -> {yn(care_ok(a, w))}',
        f'name similarity: {name_sim(a["name"], w["name"]):.2f}',
    ]


def make(kind, account, w, changes, evidence, confidence):
    p = {
        "kind": kind,
        "account_id": account["account_id"] if account else None,
        "account_name": account["name"] if account else w["name"],
        "website_name": w["name"] if w else None,
        "before": ({k: account.get(k) for k in changes}
                   if account and kind in ("UPDATE", "DUPLICATE", "STALE", "CHOW_LINK") else {}),
        "changes": changes,
        "evidence": evidence,
        "confidence": confidence,
    }
    key = json.dumps([kind, p["account_id"], w["path"] if w else None, changes], sort_keys=True)
    p["fingerprint"] = hashlib.sha1(key.encode()).hexdigest()[:12]
    return p


def build_proposals(web, crm):
    bell = next(a["account_id"] for a in crm if a["name"] == BELL_NAME)
    joined = {a["account_id"] for a in crm if a["name"] in JOINED_BELLHAVEN}
    facilities = [a for a in crm if a["billing_city"]]
    # already-handled accounts must not be proposed again, VERY IMPORTANT
    live = [a for a in facilities if not a["chow_current_account"] and not a["duplicate_of_account"]]
    pname = {a["account_id"]: a["name"].replace(" (Parent Account)", "") for a in crm}
    claimed, props, confirmed, problems = set(), [], [], []

    for w in web:
        if not (w["street"] and w["city"]):
            problems.append(f'{w["name"]}: address could not be parsed, skipped')
            continue
        t1 = [a for a in live if same_street(a, w) and same_city(a, w)]
        t2 = [] if t1 else [a for a in live if same_city(a, w) and phone_eq(a, w)]
        group = t1 or t2
        near = [f'{a["name"]} ({a["billing_street"]}, parent: {pname.get(a["parent_id"], "none")})'
                for a in live if same_city(a, w) and a not in group]

        if not group:
            payload = {
                "name": w["name"], "parent_id": bell, "billing_street": w["street"],
                "billing_city": w["city"], "billing_state": w["state"], "billing_zip": w["zip"],
                "care_type": CARE_MAP.get(w["care_offerings"][0].lower(), w["care_offerings"][0]) if w["care_offerings"] else "",
                "phone": w["phone"], "status": "Active",
            }
            ev = ["No CRM account has this street address in this city",
                  "No CRM account in this city has this phone number"]
            ev += [f"Same city, different location, left alone: {n}" for n in near]
            props.append(make("CREATE", None, w, payload, ev, "medium"))
            continue

        group = sorted(group, key=lambda a: (not phone_eq(a, w), a["parent_id"] != bell, a["parent_id"] not in joined,
                                             money(a, "lifetime_revenue") <= 0, a["account_id"]))
        s, losers = group[0], group[1:]
        claimed.update(a["account_id"] for a in group)
        tie = len(group) > 1 and not phone_eq(s, w) and s["parent_id"] != bell
        conf = "low" if tie else ("medium" if t2 else "high")
        ev = evidence_for(s, w)
        if t2:
            ev.insert(0, "Matched on phone + city/state because the street address differs")
        if len(group) > 1:
            reason = ("its phone matches the website" if phone_eq(s, w)
                      else "it is already under Bellhaven (least change)" if s["parent_id"] == bell
                      else "its parent company joined Bellhaven (About page)" if s["parent_id"] in joined
                      else "it has revenue history" if money(s, "lifetime_revenue") > 0
                      else "every signal tied, so smallest account_id (arbitrary but stable)")
            ev.append(f"Chosen among {len(group)} accounts at this location because {reason}")

        changes = {}
        if t2:
            changes["billing_street"] = w["street"]
        if s["billing_zip"] != w["zip"]:
            changes["billing_zip"] = w["zip"]
            if sorted(s["billing_zip"]) == sorted(w["zip"]):
                ev.append("zip digits are the same in a different order (likely a typo)")
        if name_sim(s["name"], w["name"]) < NAME_OK:
            changes["name"] = w["name"]
        route = None
        if s["parent_id"] != bell:
            route = sop_route(s)
            ev.append(f'parent: {pname.get(s["parent_id"], "none")} -> Bellhaven; '
                      f'revenue {money(s, "lifetime_revenue"):,.0f}, AR {money(s, "outstanding_ar"):,.0f} '
                      f'-> SOP route: {route}')
            if route == "DIRECT":
                changes["parent_id"] = bell

        if route == "CHOW":
            new = {"name": w["name"], "parent_id": bell, "billing_street": w["street"],
                   "billing_city": w["city"], "billing_state": w["state"], "billing_zip": w["zip"],
                   "care_type": s["care_type"], "phone": w["phone"], "status": "Active"}
            ch = {"create": new, "patch_old": {"chow_current_account": "<NEW_ACCOUNT_ID>"}}
            ev.append("Old account is left exactly as it is except chow_current_account")
            if losers:
                ev.append("WARNING: other accounts share this address; not processed")
            props.append(make("CHOW", s, w, ch, ev, conf))
        elif changes:
            props.append(make("UPDATE", s, w, changes, ev, conf))
        else:
            confirmed.append((w["name"], s["account_id"]))

        for l in losers:
            lev = evidence_for(l, w)
            lev.append(f'Same location as {s["name"]} ({s["account_id"]}), which is kept')
            if money(l, "lifetime_revenue") > 0 and money(l, "outstanding_ar") > 0:
                lev.append("SOP: billing history, leave this account exactly as it is, "
                           "only set chow_current_account")
                props.append(make("CHOW_LINK", l, w, {"chow_current_account": s["account_id"]},
                                  lev, "medium"))
            else:
                props.append(make("DUPLICATE", l, w,
                                  {"duplicate_of_account": s["account_id"], "status": "Inactive"},
                                  lev, "medium"))

    for a in live:
        if a["parent_id"] == bell and a["account_id"] not in claimed and a["status"] not in ("Inactive", "Needs Review"):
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
            ev = ["Under the Bellhaven parent, but no website location has this address or phone"]
            ev += [f'Same city, other company: {o["name"]} (parent: {pname.get(o["parent_id"], "none")})'
                   for o in live if o is not a and o["billing_city"].lower() == a["billing_city"].lower()
                   and o["billing_state"] == a["billing_state"]]
            if money(a, "lifetime_revenue") > 0 and money(a, "outstanding_ar") > 0:
                ev.append("Has billing history: do NOT deactivate, flag only")
            props.append(make("STALE", a, None,
                              {"status": "Needs Review", "note": STALE_NOTE}, ev, "medium"))
    return props, confirmed, problems


if __name__ == "__main__":
    web = json.loads(pathlib.Path("data/website_locations.json").read_text(encoding="utf-8"))
    crm = json.loads(pathlib.Path("samples/accounts.json").read_text(encoding="utf-8"))
    props, confirmed, problems = build_proposals(web, crm)
    pathlib.Path("data/proposals.json").write_text(json.dumps(props, indent=2), encoding="utf-8")
    counts = {}
    for p in props:
        counts[p["kind"]] = counts.get(p["kind"], 0) + 1
    print("confirmed, nothing to do:", len(confirmed))
    print("proposals:", len(props), counts)
    for pr in problems:
        print("PROBLEM:", pr)
    for kind in ("UPDATE", "CHOW", "CHOW_LINK", "CREATE", "DUPLICATE", "STALE"):
        for p in [x for x in props if x["kind"] == kind]:
            print(f'\n[{kind}] {p["account_name"]}  ({p["account_id"] or "new"})  '
                  f'confidence={p["confidence"]}  id={p["fingerprint"]}')
            if kind == "CHOW":
                print("    new account under Bellhaven + patch old:", p["changes"]["patch_old"])
            else:
                for k, v in p["changes"].items():
                    print(f'    {k}: {p["before"].get(k, "-")!r} -> {v!r}')
            for e in p["evidence"]:
                print("      -", e)
