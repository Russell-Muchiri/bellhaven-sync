import os, json, requests

BASE = "https://analyst-assessment-production.up.railway.app"
H = {"Authorization": f"Bearer {os.environ['BH_TOKEN']}"}
PORTSMOUTH = "001CF3LDWVRGL09P4F"
URL = f"{BASE}/api/v1/accounts/{PORTSMOUTH}"


def show(label, r):
    print(f"\n=== {label}: HTTP {r.status_code}")
    try:
        print(json.dumps(r.json(), indent=2)[:2000])
    except Exception:
        print(r.text[:500])


show("BEFORE", requests.get(URL, headers=H, timeout=30))

answer = input("\nPATCH billing_zip 45626 -> 45662 on Portsmouth? type yes: ")
if answer.strip().lower() == "yes":
    show("PATCH RESULT", requests.patch(URL, headers=H, json={"billing_zip": "45662"}, timeout=30))
    show("AFTER", requests.get(URL, headers=H, timeout=30))
else:
    print("Nothing written.")
