# Bellhaven CRM sync

Keeps the CRM's picture of Bellhaven Senior Living in line with Bellhaven's own website.
Every day it compares the two, proposes fixes with evidence, and waits for a human.
**Nothing is written to the CRM until a person approves it.**

## How it works

```
[1 SCRAPE] -> [2 FETCH CRM] -> [3 MATCH + CLASSIFY] -> [4 REVIEW] -> [5 WRITE BACK]
 scraper.py     crm.py           matcher.py              app.py         apply.py
                                 store.py (ledger)       decide.py
```

| File | Job |
|---|---|
| `scraper.py` | Reads every page of the community directory, then each community's detail page (street, zip and phone are only there). |
| `crm.py` | Talks to the CRM API: paged fetch, get, patch, create. Every write checks the server's receipt. |
| `matcher.py` | Matches each website location to CRM accounts and turns differences into proposals. |
| `store.py` | The decision ledger (`data/decisions.db`, SQLite). Remembers every proposal and what a human decided. |
| `pipeline.py` | Runs steps 1 to 3 and updates the ledger. Proposes only; never writes to the CRM. |
| `app.py` | Local review app (http://127.0.0.1:5000): evidence, before/after, Approve / Reject. |
| `decide.py` | The same decisions from the terminal. |
| `apply.py` | Applies one approved proposal, re-checking the CRM and the SOP at write time. |
| `ledger.py` | Keeps the ledger alive between scheduled runs on a git branch called `state`. |

### Matching

1. **Tier 1:** same normalised street + city + state ("Street" = "St", "N." = "North", etc.).
2. **Tier 2:** if no street match, same city + state + phone (catches PO Box billing addresses and typos).
3. No match: propose **CREATE** under Bellhaven.

Several accounts at one location: one survivor is chosen by phone match, then already under Bellhaven,
then parent company joined Bellhaven (About page), then revenue history, then smallest id.
A choice made only by the last rule is labelled **low confidence**.

### Proposal kinds

| Kind | When | Change |
|---|---|---|
| UPDATE | Zip, name, street or parent differs | Patch the fields |
| CHOW | Wrong parent **and** revenue > 0 **and** AR > 0 | Create a new account under Bellhaven; old account only gets `chow_current_account` |
| CHOW_LINK | A duplicate/old account with revenue **and** AR | Only set `chow_current_account`; never deactivated |
| DUPLICATE | Extra account at the same location, no billing history | `duplicate_of_account` + `Inactive` (the API has no delete) |
| CREATE | On the website, not in the CRM | New account under Bellhaven |
| STALE | Under Bellhaven but not on the website | `Needs Review` + note (never guessed as Inactive) |

### Safe re-runs (two layers)

- **The CRM remembers applied changes.** Once applied, the CRM matches the website and the matcher stops proposing.
- **The ledger remembers everything else.** Each proposal has a fingerprint (kind + account + location + changes).
  A rejected fingerprint is never queued again; a proposal that disappears is marked `superseded`, and revived if it returns.

## Run it locally (Windows PowerShell)

```powershell
pip install -r requirements.txt
$env:BH_TOKEN = "your-token"     # never put the token in a file
python ledger.py restore         # get the latest ledger from the 'state' branch
python pipeline.py               # scrape, compare, queue proposals
python app.py                    # review at http://127.0.0.1:5000
python ledger.py save            # publish your decisions
```

If `save` prints `REFUSED`, the scheduled job saved in the meantime: run `restore` and redo your decisions.

## Schedule

`.github/workflows/daily-sync.yml` runs daily at 05:17 UTC (08:17 Nairobi), or by hand from the Actions tab:
install, **run the tests**, restore the ledger, run the pipeline, save the ledger.
The token comes from the repository secret `BH_TOKEN`. The job only proposes; approving happens in the local app.

## Tests

```powershell
python -m pytest
```

22 tests with a fake CRM and a temporary database (no network, real ledger untouched):
`test_sop.py` (billing SOP at propose, apply and retry), `test_reruns.py` (re-run safety, including what is lost if the ledger is deleted),
`test_guards.py` (broken scrape aborts, unreadable addresses reported, stale accounts only flagged).
`try_break.py` flips the SOP's `and` to `or`, shows 4 tests failing, and restores the file.

## Repo layout

`scratch/` holds the exploration and patch scripts used while building this (kept to show the process; not part of the system).
`data/` and `samples/` are git-ignored: they hold live CRM data.
