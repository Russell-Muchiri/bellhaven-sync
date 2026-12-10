"""Shared building blocks for the tests. Nothing here touches the network or your real ledger."""
import copy
import pytest
import crm, store

BELL = "BELL0000000000001"


def account(account_id, **over):
    """A CRM account with sensible defaults. Override only what a test cares about."""
    a = {
        "account_id": account_id, "name": "Bellhaven of Testville", "parent_id": BELL,
        "billing_street": "100 Main Street", "billing_city": "Testville", "billing_state": "OH",
        "billing_zip": "44000", "phone": "(330) 555-0100", "care_type": "Assisted Living",
        "status": "Active", "lifetime_revenue": 0, "outstanding_ar": 0,
        "chow_current_account": "", "duplicate_of_account": "",
    }
    a.update(over)
    return a


def parent(account_id, name):
    """A parent account: no address, which is how the matcher tells parents from facilities."""
    return account(account_id, name=name, parent_id="", billing_street="", billing_city="",
                   billing_state="", billing_zip="", phone="")


def location(**over):
    """One community as the scraper returns it."""
    w = {
        "name": "Bellhaven of Testville", "street": "100 Main St.", "city": "Testville",
        "state": "OH", "zip": "44000", "phone": "330-555-0100",
        "care_offerings": ["Assisted Living"], "path": "/communities/testville",
    }
    w.update(over)
    return w


def base_crm(*facilities):
    return [parent(BELL, "Bellhaven Senior Living (Parent Account)"),
            parent("OTHER000000000001", "Acme Care (Parent Account)"),
            *facilities]


class FakeCRM:
    """Stands in for the real API. Stores accounts in a dict and records every write."""

    def __init__(self, accounts):
        self.db = {a["account_id"]: copy.deepcopy(a) for a in accounts}
        self.writes = []            # every patch/create, in order
        self.fail_next_patch = False
        self._n = 0

    def fetch_all_accounts(self):
        return [copy.deepcopy(a) for a in self.db.values()]

    def get_account(self, account_id):
        return copy.deepcopy(self.db[account_id])      # KeyError = "404", like the real API raising

    def patch_account(self, account_id, fields):
        if self.fail_next_patch:
            self.fail_next_patch = False
            raise RuntimeError("simulated network failure")
        self.writes.append(("patch", account_id, dict(fields)))
        self.db[account_id].update(fields)
        return {"fields": list(fields)}

    def create_account(self, payload):
        self._n += 1
        new_id = f"NEW{self._n:014d}"
        self.writes.append(("create", new_id, dict(payload)))
        self.db[new_id] = account(new_id, **payload)
        return new_id


@pytest.fixture
def fake_crm(monkeypatch):
    """Use as: fake = fake_crm([...accounts...]). Swaps the real crm functions for the fake's."""
    def install(accounts):
        fake = FakeCRM(accounts)
        for name in ("fetch_all_accounts", "get_account", "patch_account", "create_account"):
            monkeypatch.setattr(crm, name, getattr(fake, name))
        return fake
    return install


@pytest.fixture
def ledger(tmp_path):
    """A fresh, empty decisions database in a temp folder. Your real data/decisions.db is never touched."""
    conn = store.connect(str(tmp_path / "decisions.db"))
    yield conn
    conn.close()
