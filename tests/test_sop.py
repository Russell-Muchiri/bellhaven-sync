"""The billing SOP: the rule that must never break.
An account that needs a new parent AND has revenue history AND outstanding AR
is never re-parented. It stays exactly as it is; a new account is created under
Bellhaven, and the old one only gets chow_current_account pointing at it."""
import pytest
import apply, store
from matcher import sop_route, build_proposals
from conftest import BELL, account, location, base_crm

ACME = "OTHER000000000001"


@pytest.mark.parametrize("revenue, ar, expected", [
    (1000, 500, "CHOW"),     # both: billing history must be preserved
    (1000, 0,   "DIRECT"),   # revenue but nothing owed: simple re-parent is allowed
    (0,    500, "DIRECT"),   # owed but no history: simple re-parent is allowed
    (0,    0,   "DIRECT"),
    (None, None, "DIRECT"),  # missing values count as zero, they don't crash
])
def test_sop_route_needs_revenue_AND_ar(revenue, ar, expected):
    assert sop_route({"lifetime_revenue": revenue, "outstanding_ar": ar}) == expected


def test_history_account_under_wrong_parent_becomes_chow_not_reparent():
    crm = base_crm(account("A1", parent_id=ACME, lifetime_revenue=5000, outstanding_ar=200))
    props, _, _ = build_proposals([location()], crm)

    assert [p["kind"] for p in props] == ["CHOW"]
    ch = props[0]["changes"]
    assert ch["create"]["parent_id"] == BELL                       # the NEW account goes under Bellhaven
    assert ch["patch_old"] == {"chow_current_account": "<NEW_ACCOUNT_ID>"}   # the ONLY change to the old one
    assert "parent_id" not in ch


def test_no_ar_means_plain_reparent():
    crm = base_crm(account("A1", parent_id=ACME, lifetime_revenue=5000, outstanding_ar=0))
    props, _, _ = build_proposals([location()], crm)

    assert [p["kind"] for p in props] == ["UPDATE"]
    assert props[0]["changes"]["parent_id"] == BELL


def test_duplicate_with_billing_history_is_linked_not_deactivated():
    survivor = account("A1")                                            # phone matches the website
    loser = account("A2", phone="(330) 555-9999", lifetime_revenue=800, outstanding_ar=50)
    props, _, _ = build_proposals([location()], base_crm(survivor, loser))

    assert [p["kind"] for p in props] == ["CHOW_LINK"]
    assert props[0]["account_id"] == "A2"
    assert props[0]["changes"] == {"chow_current_account": "A1"}      # no status change, no Inactive


def _approve(conn, p):
    store.sync(conn, [p])
    assert store.set_status(conn, p["fingerprint"], ["pending"], "approved")


def test_apply_rechecks_sop_at_write_time(fake_crm, ledger):
    """Proposed when the account had no AR. By approval time it has AR. Apply must refuse."""
    crm = base_crm(account("A1", parent_id=ACME, lifetime_revenue=5000, outstanding_ar=0))
    p = build_proposals([location()], crm)[0][0]
    assert p["kind"] == "UPDATE"

    crm[-1]["outstanding_ar"] = 300                     # the world changed after the proposal
    fake = fake_crm(crm)
    _approve(ledger, p)
    result = apply.run(ledger, p["fingerprint"])

    assert result.startswith("FAILED")
    assert fake.writes == []                            # nothing was written to the CRM
    assert fake.db["A1"]["parent_id"] == ACME
    assert store.counts(ledger) == {"failed": 1}


def test_apply_chow_creates_new_and_leaves_old_untouched(fake_crm, ledger):
    crm = base_crm(account("A1", parent_id=ACME, lifetime_revenue=5000, outstanding_ar=200))
    p = build_proposals([location()], crm)[0][0]
    fake = fake_crm(crm)
    _approve(ledger, p)
    apply.run(ledger, p["fingerprint"])

    kinds = [w[0] for w in fake.writes]
    assert kinds == ["create", "patch"]                 # order matters: we need the new id first
    new_id = fake.writes[0][1]
    assert fake.writes[1] == ("patch", "A1", {"chow_current_account": new_id})
    assert fake.db["A1"]["parent_id"] == ACME           # old account keeps its parent
    assert fake.db[new_id]["parent_id"] == BELL


def test_chow_retry_after_crash_never_creates_twice(fake_crm, ledger):
    """Create succeeds, then the patch fails. Retrying must reuse the account already created."""
    crm = base_crm(account("A1", parent_id=ACME, lifetime_revenue=5000, outstanding_ar=200))
    p = build_proposals([location()], crm)[0][0]
    fake = fake_crm(crm)
    _approve(ledger, p)

    fake.fail_next_patch = True
    assert apply.run(ledger, p["fingerprint"]).startswith("FAILED")
    assert apply.run(ledger, p["fingerprint"]).startswith("applied")

    creates = [w for w in fake.writes if w[0] == "create"]
    assert len(creates) == 1
    assert fake.db["A1"]["chow_current_account"] == creates[0][1]
