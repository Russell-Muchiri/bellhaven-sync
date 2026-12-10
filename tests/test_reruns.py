"""Safe re-runs: running the pipeline again must never re-propose something already decided."""
import pathlib
import apply, store
from matcher import build_proposals
from conftest import account, location, base_crm


def test_same_input_gives_same_fingerprints_and_nothing_new(ledger):
    crm = base_crm(account("A1", billing_zip="44001"))          # zip differs -> one UPDATE
    first, _, _ = build_proposals([location()], crm)
    second, _, _ = build_proposals([location()], crm)

    assert [p["fingerprint"] for p in first] == [p["fingerprint"] for p in second]
    assert store.sync(ledger, first) == (1, 0, 0)               # (new, came back, no longer needed)
    assert store.sync(ledger, second) == (0, 0, 0)


def test_rejected_stays_rejected_on_rerun(ledger):
    props, _, _ = build_proposals([location()], base_crm(account("A1", billing_zip="44001")))
    store.sync(ledger, props)
    store.set_status(ledger, props[0]["fingerprint"], ["pending"], "rejected")

    store.sync(ledger, props)                                   # tomorrow's run proposes it again...
    assert store.counts(ledger) == {"rejected": 1}              # ...and the ledger says no


def test_applied_change_disappears_because_crm_now_agrees(fake_crm, ledger):
    """Layer 1: once applied, the CRM matches the website, so the matcher has nothing to say."""
    crm = base_crm(account("A1", billing_zip="44001"))
    props, _, _ = build_proposals([location()], crm)
    fake = fake_crm(crm)
    store.sync(ledger, props)
    store.set_status(ledger, props[0]["fingerprint"], ["pending"], "approved")
    apply.run(ledger, props[0]["fingerprint"])

    again, confirmed, _ = build_proposals([location()], fake.fetch_all_accounts())
    assert again == []
    assert confirmed == [("Bellhaven of Testville", "A1")]


def test_losing_the_ledger_forgets_rejections_but_not_applied_changes(fake_crm, tmp_path):
    """The retrieval question, as a test. This is WHY the ledger lives on the 'state' branch."""
    web = [location(),
           location(name="Bellhaven of Otherton", street="9 Oak Ave", city="Otherton",
                    phone="330-555-0200", path="/communities/otherton")]
    crm = base_crm(account("A1", billing_zip="44001"),
                   account("B1", name="Bellhaven of Otherton", billing_street="9 Oak Avenue",
                           billing_city="Otherton", phone="330-555-0200", billing_zip="44009"))
    fake = fake_crm(crm)
    old = store.connect(str(tmp_path / "old.db"))
    props, _, _ = build_proposals(web, fake.fetch_all_accounts())
    store.sync(old, props)
    applied_fp, rejected_fp = (p["fingerprint"] for p in sorted(props, key=lambda p: p["account_id"]))
    store.set_status(old, applied_fp, ["pending"], "approved")
    apply.run(old, applied_fp)                                  # A1 fixed in the CRM
    store.set_status(old, rejected_fp, ["pending"], "rejected") # B1 rejected: lives ONLY in the ledger

    fresh = store.connect(str(tmp_path / "fresh.db"))          # the ledger is gone
    again, _, _ = build_proposals(web, fake.fetch_all_accounts())

    assert [p["account_id"] for p in again] == ["B1"]           # A1 stays quiet: the CRM remembers
    assert store.sync(fresh, again) == (1, 0, 0)                # B1 comes back as brand new
    assert store.counts(fresh) == {"pending": 1}
    old.close(); fresh.close()              # Windows can't delete open database files


def test_vanished_proposal_is_superseded_then_revived(ledger):
    props, _, _ = build_proposals([location()], base_crm(account("A1", billing_zip="44001")))
    store.sync(ledger, props)
    assert store.sync(ledger, []) == (0, 0, 1)                  # gone today -> superseded
    assert store.sync(ledger, props) == (0, 1, 0)               # back tomorrow -> pending again
    assert store.counts(ledger) == {"pending": 1}


def test_apply_only_runs_on_approved_and_only_once(fake_crm, ledger):
    crm = base_crm(account("A1", billing_zip="44001"))
    props, _, _ = build_proposals([location()], crm)
    fake = fake_crm(crm)
    fp = props[0]["fingerprint"]
    store.sync(ledger, props)

    assert apply.run(ledger, fp).startswith("not applied")     # pending: a human hasn't said yes
    assert fake.writes == []
    store.set_status(ledger, fp, ["pending"], "approved")
    assert apply.run(ledger, fp).startswith("applied")
    assert apply.run(ledger, fp).startswith("not applied")     # double click does nothing
    assert len(fake.writes) == 1


def test_create_adopts_existing_instead_of_creating_twice(fake_crm, ledger):
    """If the new account already exists (e.g. a crash after create), apply finds it, doesn't create again."""
    crm = base_crm()
    props, _, _ = build_proposals([location()], crm)
    assert props[0]["kind"] == "CREATE"
    fake = fake_crm(crm)
    fake.create_account(props[0]["changes"])                    # someone already created it
    store.sync(ledger, props)
    store.set_status(ledger, props[0]["fingerprint"], ["pending"], "approved")

    assert "adopted_existing" in apply.run(ledger, props[0]["fingerprint"])
    assert len([w for w in fake.writes if w[0] == "create"]) == 1
