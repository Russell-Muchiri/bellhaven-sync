# Writeup — Bellhaven CRM sync

<!-- DRAFT: rewrite in your own words. Fill every [ ] before submitting. -->

**What I built.** A daily pipeline that scrapes Bellhaven's website (all directory pages plus each community's
detail page), pulls every CRM account, and matches them by normalised street + city/state, falling back to phone
+ city/state. Each difference becomes a proposal with evidence and a confidence label. A local review app lets a
person approve or reject; only approved proposals are written, and each write re-checks the CRM and the billing
SOP first. Final run: 35 website locations, 126 CRM accounts, 33 confirmed unchanged; [21] changes applied,
[1] rejected, [1] left pending for the demo.

**Key decisions.**
- The billing SOP is checked twice: when proposing and again at write time, because revenue or AR can change between the two.
- No guessing on absence: an account missing from the website is set to Needs Review, never Inactive.
- Ties are explicit: when only the "smallest id" rule picks a survivor (Kettering), the proposal is labelled low confidence.
- Re-runs are safe in two layers: applied changes make the CRM agree; rejections live in the ledger, keyed by a fingerprint.
- The ledger survives GitHub's throwaway runners on a git `state` branch, with a guard that refuses to overwrite a newer version.

**What I checked and found nothing.** No CRM account had `chow_current_account` or `duplicate_of_account` set, so there
were no existing link chains to follow; duplicates had to be resolved from address and billing evidence.

**Judgement calls.** Rejected Ashtabula's street change: everything else matched, and the CRM's PO Box is a
*billing* address that may be deliberate. Leaving it costs nothing; changing it could misroute invoices.

**Limitations and what I'd do next.**
- Replace the SQLite-on-a-branch ledger with a hosted database (the branch gets a binary commit every day and can't be diffed).
- Detect PO Boxes and skip street proposals for them, instead of relying on a reviewer to reject.
- Phone numbers are used as evidence but not updated.
- The scheduled run has only been tested against a local fake remote until the first live run.

**Time spent:** [your honest estimate]. **AI use:** [how you used the AI tools, in your words].
