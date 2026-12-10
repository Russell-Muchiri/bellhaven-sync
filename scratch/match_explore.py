import json, re, pathlib
from difflib import SequenceMatcher

ABBR = {
    "street": "st", "avenue": "ave", "road": "rd", "lane": "ln", "drive": "dr",
    "boulevard": "blvd", "court": "ct", "place": "pl", "highway": "hwy",
    "parkway": "pkwy", "circle": "cir", "terrace": "ter",
    "north": "n", "south": "s", "east": "e", "west": "w",
    "northwest": "nw", "northeast": "ne", "southwest": "sw", "southeast": "se",
}


def norm_street(s):
    s = (s or "").lower().replace(".", "")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(ABBR.get(w, w) for w in s.split())


def digits(s):
    return re.sub(r"\D", "", s or "")


web = json.loads(pathlib.Path("data/website_locations.json").read_text(encoding="utf-8"))
crm = json.loads(pathlib.Path("samples/accounts.json").read_text(encoding="utf-8"))
BELL = next(a["account_id"] for a in crm if a["name"] == "Bellhaven Senior Living (Parent Account)")
facilities = [a for a in crm if a["billing_city"]]   # parent companies have no address

matched = set()
for w in web:
    cands = []
    for a in facilities:
        addr = (norm_street(a["billing_street"]) == norm_street(w["street"])
                and a["billing_zip"] == w["zip"])
        city = (a["billing_city"].lower() == (w["city"] or "").lower()
                and a["billing_state"] == w["state"])
        if not (addr or city):
            continue
        phone = digits(a["phone"]) == digits(w["phone"])
        sim = SequenceMatcher(None, a["name"].lower(), w["name"].lower()).ratio()
        cands.append((addr, phone, sim, city, a))
    cands.sort(key=lambda c: (c[0], c[1], c[2]), reverse=True)
    print(f'\n{w["name"]}  [{w["street"]}, {w["city"]} {w["state"]}]')
    if not cands:
        print("    NO CANDIDATE")
        continue
    for addr, phone, sim, city, a in cands:
        tags = ("A" if addr else "-") + ("P" if phone else "-") + ("C" if city else "-")
        parent = a["parent_name"].replace(" (Parent Account)", "") or "(none)"
        print(f'    {tags} sim={sim:.2f} {a["name"]} | {parent} | {a["account_id"]}')
        if addr:
            matched.add(a["account_id"])

print("\n--- Under Bellhaven in the CRM but NO address match to any website location ---")
for a in facilities:
    if a["parent_id"] == BELL and a["account_id"] not in matched:
        print(a["account_id"], "|", a["name"], "|", a["billing_street"], "|", a["billing_city"])
