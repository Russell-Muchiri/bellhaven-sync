import json, pathlib
web = json.loads(pathlib.Path("data/website_locations.json").read_text(encoding="utf-8"))
crm = json.loads(pathlib.Path("samples/accounts.json").read_text(encoding="utf-8"))
WANT = ["Kettering", "Port Clinton", "Shores of Erie", "Monroe",
        "Union Square", "Portsmouth", "Ashtabula", "Zanesville"]
for key in WANT:
    for w in [x for x in web if key.lower() in x["name"].lower()]:
        print("\n=== WEBSITE:", w["name"])
        print("    ", w["street"], "|", w["city"], w["state"], w["zip"], "|",
              w["phone"], "|", w["care_offerings"])
        for a in crm:
            if (a["billing_city"].lower() == w["city"].lower()
                    and a["billing_state"] == w["state"]):
                print("  CRM", a["account_id"], "|", a["name"], "|",
                      a["parent_name"].replace(" (Parent Account)", "") or "(none)")
                print("      ", a["billing_street"], "|", a["billing_zip"], "|", a["phone"],
                      "|", a["care_type"], "| rev", a["lifetime_revenue"],
                      "ar", a["outstanding_ar"], "|", a["status"], "|", a["updated_at"])
