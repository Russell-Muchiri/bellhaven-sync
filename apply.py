import json
import crm, store
from matcher import norm_street, money


def _history(a):
    """Revenue history AND outstanding AR: billing needs this account preserved."""
    return money(a, "lifetime_revenue") > 0 and money(a, "outstanding_ar") > 0


def _check_unchanged(current, before):
    changed = {k: (v, current.get(k)) for k, v in before.items() if current.get(k) != v}
    if changed:
        raise RuntimeError(f"CRM changed since this was proposed {changed}. Re-run the pipeline.")


def _find_existing(payload):
    """An account already at this address under the same parent (guards against double-creating)."""
    for a in crm.fetch_all_accounts():
        if (a["parent_id"] == payload["parent_id"]
                and a["billing_city"].lower() == payload["billing_city"].lower()
                and a["billing_state"] == payload["billing_state"]
                and norm_street(a["billing_street"]) == norm_street(payload["billing_street"])):
            return a["account_id"]
    return None


def _do_chow(p, old, progress):
    ch = p["changes"]
    if not _history(old):
        raise RuntimeError("SOP route changed: no longer revenue AND AR. Re-run the pipeline.")
    new_id = progress.get("new_account_id")
    if not new_id:
        new_id = _find_existing(ch["create"]) or crm.create_account(ch["create"])
        progress["new_account_id"] = new_id          # remembered even if the next step fails
    if old.get("chow_current_account") not in ("", new_id):
        raise RuntimeError(f'old account already points at {old.get("chow_current_account")}')
    crm.patch_account(p["account_id"], {"chow_current_account": new_id})
    return {"new_account_id": new_id, "old_account": p["account_id"]}


def _do(p, progress):
    kind, ch = p["kind"], p["changes"]
    if kind == "CREATE":
        existing = _find_existing(ch)
        if existing:
            return {"adopted_existing": existing}
        return {"created": crm.create_account(ch)}
    cur = crm.get_account(p["account_id"])
    if kind == "CHOW":
        return _do_chow(p, cur, progress)
    _check_unchanged(cur, p["before"])
    if kind == "UPDATE" and "parent_id" in ch and _history(cur):
        raise RuntimeError("SOP: this account now has revenue AND AR, so it must not be re-parented.")
    if kind == "DUPLICATE":
        if _history(cur):
            raise RuntimeError("SOP: this account has revenue AND AR, so it must not be deactivated.")
        crm.get_account(ch["duplicate_of_account"])      # the survivor must exist
    if kind == "CHOW_LINK":
        if not _history(cur):
            raise RuntimeError("SOP route changed: no billing history now. Re-run the pipeline.")
        crm.get_account(ch["chow_current_account"])      # the successor must exist
    crm.patch_account(p["account_id"], ch)
    return {"patched": sorted(ch)}


def run(conn, fingerprint):
    """Apply one APPROVED (or previously failed) proposal. Safe to call twice."""
    row = conn.execute("SELECT * FROM proposals WHERE fingerprint = ?", (fingerprint,)).fetchone()
    if row is None:
        return "unknown proposal"
    p = json.loads(row["data"])
    progress = {}
    if row["result"]:
        saved = json.loads(row["result"])
        if saved.get("new_account_id"):
            progress["new_account_id"] = saved["new_account_id"]
    # claim it: only one caller can move approved/failed -> applying
    if not store.set_status(conn, fingerprint, ["approved", "failed"], "applying", progress or None):
        return f"not applied: proposal is '{row['status']}', not approved"
    try:
        out = _do(p, progress)
    except Exception as e:
        out = dict(progress)
        out["error"] = str(e)
        store.set_status(conn, fingerprint, ["applying"], "failed", out)
        return f"FAILED: {e}"
    store.set_status(conn, fingerprint, ["applying"], "applied", out)
    return "applied " + json.dumps(out)
