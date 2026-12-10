import sys, json
import store, apply


def summary(p):
    if p["kind"] == "CHOW":
        return "create a NEW account under Bellhaven, then link the old one to it"
    if p["kind"] == "CREATE":
        return "create " + p["website_name"] + " under Bellhaven"
    return ", ".join(f'{k}: {p["before"].get(k)!r} -> {v!r}' for k, v in p["changes"].items())


def main():
    conn = store.connect()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    arg = sys.argv[2] if len(sys.argv) > 2 else None
    if cmd == "list":
        status = arg or "pending"
        for p in store.list_by_status(conn, status):
            print(f'{p["fingerprint"]}  {p["kind"]:9} {p["confidence"]:6} {p["account_name"][:36]:36} {summary(p)[:90]}')
        print("queue:", store.counts(conn))
    elif cmd == "show":
        row = conn.execute("SELECT * FROM proposals WHERE fingerprint = ?", (arg,)).fetchone()
        p = json.loads(row["data"])
        print(row["status"], "|", p["kind"], "|", p["account_name"], "|", p["confidence"])
        print(summary(p))
        for e in p["evidence"]:
            print("  -", e)
        if row["result"]:
            print("result:", row["result"])
    elif cmd == "approve":
        if store.set_status(conn, arg, ["pending"], "approved"):
            print(apply.run(conn, arg))
        else:
            print("not pending, nothing done")
    elif cmd == "reject":
        print("rejected" if store.set_status(conn, arg, ["pending"], "rejected") else "not pending, nothing done")
    elif cmd == "reopen":
        print("reopened" if store.set_status(conn, arg, ["rejected"], "pending") else "not rejected, nothing done")
    else:
        print("commands: list [status] | show <id> | approve <id> | reject <id> | reopen <id>")


main()
