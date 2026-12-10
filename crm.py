import os, requests

BASE = "https://analyst-assessment-production.up.railway.app"


def _headers():
    return {"Authorization": f"Bearer {os.environ['BH_TOKEN']}"}


def fetch_all_accounts():
    accounts, page = [], 1
    while True:
        r = requests.get(f"{BASE}/api/v1/accounts", headers=_headers(),
                         params={"page": page, "page_size": 50}, timeout=30)
        r.raise_for_status()
        body = r.json()
        accounts += body["data"]
        if not body["data"] or len(accounts) >= body["total"]:
            return accounts
        page += 1


def get_account(account_id):
    r = requests.get(f"{BASE}/api/v1/accounts/{account_id}", headers=_headers(), timeout=30)
    r.raise_for_status()
    return r.json()


def patch_account(account_id, fields):
    """Change fields on an account, and verify the server says it applied them all."""
    r = requests.patch(f"{BASE}/api/v1/accounts/{account_id}", headers=_headers(),
                       json=fields, timeout=30)
    r.raise_for_status()
    receipt = r.json()
    missing = set(fields) - set(receipt.get("fields", []))
    if missing:
        raise RuntimeError(f"server did not apply {sorted(missing)}; receipt was {receipt}")
    return receipt


def create_account(payload):
    """Create an account and return its new id (the receipt is the only place we learn it)."""
    r = requests.post(f"{BASE}/api/v1/accounts", headers=_headers(), json=payload, timeout=30)
    r.raise_for_status()
    body = r.json()
    if body.get("message") != "created" or not body.get("account_id"):
        raise RuntimeError(f"unexpected create receipt: {body}")
    return body["account_id"]
