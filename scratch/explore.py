import os, json, pathlib, requests

BASE = "https://analyst-assessment-production.up.railway.app"
TOKEN = os.environ["BH_TOKEN"]
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
out = pathlib.Path("samples")
out.mkdir(exist_ok=True)

pages = [("home", "/"), ("list1", "/communities"),
         ("list3", "/communities?page=3"),
         ("detail", "/communities/bellhaven-of-owosso")]
for name, path in pages:
    r = requests.get(BASE + path, timeout=30)
    r.raise_for_status()
    (out / f"{name}.html").write_text(r.text, encoding="utf-8")
    print("saved", name, len(r.text), "characters")

accounts, page = [], 1
while True:
    r = requests.get(f"{BASE}/api/v1/accounts", headers=HEADERS,
                     params={"page": page, "page_size": 50}, timeout=30)
    r.raise_for_status()
    body = r.json()
    accounts += body["data"]
    if not body["data"] or len(accounts) >= body["total"]:
        break
    page += 1
(out / "accounts.json").write_text(json.dumps(accounts, indent=2))
print("accounts fetched:", len(accounts), "of", body["total"])

print("\n--- /me ---")
print(requests.get(f"{BASE}/api/v1/me", headers=HEADERS, timeout=30).json())

print("\n--- DETAIL PAGE HTML ---")
print((out / "detail.html").read_text(encoding="utf-8"))

html = (out / "list1.html").read_text(encoding="utf-8")
i = html.find("Maplewood")
print("\n--- LIST PAGE SNIPPET ---")
print(html[max(0, i - 500): i + 700])

print("\n--- ACCOUNTS WITHOUT 'bellhaven' IN NAME ---")
for a in accounts:
    if "bellhaven" not in a["name"].lower():
        print(a["account_id"], "|", a["name"], "|", a["parent_name"], "|",
              a["billing_city"], a["billing_state"], "|",
              a["lifetime_revenue"], a["outstanding_ar"], "|", a["status"])
