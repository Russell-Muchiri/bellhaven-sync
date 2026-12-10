import json, pathlib
import scraper, crm, store
from matcher import build_proposals

MIN_LOCATIONS = 20    # a scrape smaller than this is a broken scrape, not "everything closed"
MIN_ACCOUNTS = 50


def run(db_path=store.DB):
    data = pathlib.Path("data")
    data.mkdir(exist_ok=True)

    web, declared, pages = scraper.scrape_all()
    if len(web) < MIN_LOCATIONS:
        raise SystemExit(f"ABORT: only {len(web)} website locations scraped; refusing to compare")
    accounts = crm.fetch_all_accounts()
    if len(accounts) < MIN_ACCOUNTS:
        raise SystemExit(f"ABORT: only {len(accounts)} CRM accounts fetched; refusing to compare")

    (data / "website_locations.json").write_text(json.dumps(web, indent=2, ensure_ascii=False), encoding="utf-8")
    (data / "crm_snapshot.json").write_text(json.dumps(accounts, indent=2), encoding="utf-8")

    props, confirmed, problems = build_proposals(web, accounts)
    (data / "proposals.json").write_text(json.dumps(props, indent=2), encoding="utf-8")

    conn = store.connect(db_path)
    new, revived, superseded = store.sync(conn, props)

    print(f"website locations : {len(web)} (directory declared {declared})")
    print(f"CRM accounts      : {len(accounts)}")
    print(f"confirmed         : {len(confirmed)}")
    print(f"proposals found   : {len(props)}")
    print(f"  new to the queue    : {new}")
    print(f"  came back           : {revived}")
    print(f"  no longer needed    : {superseded}")
    print("queue now         :", store.counts(conn))
    for pr in problems:
        print("PROBLEM:", pr)
    return props


if __name__ == "__main__":
    run()
