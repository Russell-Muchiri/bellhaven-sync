import os, json, pathlib, requests

BASE = "https://analyst-assessment-production.up.railway.app"
H = {"Authorization": f"Bearer {os.environ['BH_TOKEN']}"}
props = json.loads(pathlib.Path("data/proposals.json").read_text(encoding="utf-8"))
p = next(x for x in props if x["kind"] == "CREATE" and x["website_name"] == "Bellhaven of Batavia")
payload = p["changes"]


def accounts_in_city():
    r = requests.get(f"{BASE}/api/v1/accounts", headers=H, timeout=30,
                     params={"city": payload["billing_city"], "state": payload["billing_state"]})
    r.raise_for_status()
    return r.json()["data"]


# Guard: never create the same account twice
same = [a for a in accounts_in_city()
        if a["billing_street"].lower() == payload["billing_street"].lower()]
if same:
    print("Already exists, refusing to create:", same[0]["account_id"])
    raise SystemExit

print("Payload to send:")
print(json.dumps(payload, indent=2))
if input("\nPOST this new account? type yes: ").strip().lower() != "yes":
    raise SystemExit("Nothing written.")

r = requests.post(f"{BASE}/api/v1/accounts", headers=H, json=payload, timeout=30)
print("\n=== POST RESULT: HTTP", r.status_code)
print(r.text[:1500])

print("\n=== ACCOUNTS NOW IN BATAVIA")
print(json.dumps(accounts_in_city(), indent=2))
