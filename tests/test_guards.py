"""Safety guards: the system should refuse to act on bad input rather than make a mess."""
import pathlib
import pytest
import crm, pipeline, scraper
from matcher import build_proposals, STALE_NOTE
from conftest import account, location, base_crm


def test_tiny_scrape_aborts_before_touching_crm_or_ledger(monkeypatch, tmp_path):
    """3 communities instead of 35 means the scraper broke, not that 32 communities closed."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(scraper, "scrape_all", lambda: ([location()] * 3, 34, 3))
    def must_not_be_called():
        raise AssertionError("CRM was fetched after a broken scrape")
    monkeypatch.setattr(crm, "fetch_all_accounts", must_not_be_called)

    with pytest.raises(SystemExit, match="ABORT"):
        pipeline.run(db_path=str(tmp_path / "decisions.db"))
    assert not (tmp_path / "decisions.db").exists()


def test_unparsable_address_is_reported_not_guessed():
    props, _, problems = build_proposals([location(street="")], base_crm(account("A1")))
    assert len(problems) == 1 and "could not be parsed" in problems[0]
    assert [p["kind"] for p in props] == ["STALE"]   # A1 is now unmatched; flagged for review, not deleted


def test_stale_account_is_flagged_never_deactivated():
    props, _, _ = build_proposals([], base_crm(account("A1", lifetime_revenue=900, outstanding_ar=90)))
    assert [p["kind"] for p in props] == ["STALE"]
    assert props[0]["changes"] == {"status": "Needs Review", "note": STALE_NOTE}


def test_already_flagged_account_is_not_flagged_again():
    """The patch_stale fix: an account already in Needs Review must not keep coming back."""
    props, _, _ = build_proposals([], base_crm(account("A1", status="Needs Review")))
    assert props == []
