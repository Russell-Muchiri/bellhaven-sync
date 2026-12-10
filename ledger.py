"""Keeps data/decisions.db alive between scheduled runs by storing it on a git branch called 'state'."""
import sys, shutil, tempfile, pathlib, subprocess, datetime

LEDGER = pathlib.Path("data/decisions.db")
BASE = pathlib.Path("data/.ledger_base")     # which version of the ledger this run started from
BRANCH = "state"
BOT = ["-c", "user.name=bellhaven-sync-bot", "-c", "user.email=bellhaven-sync-bot@users.noreply.github.com"]


def git(*args, cwd=None, check=True):
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True, text=True)


def remote_has_branch():
    return git("fetch", "origin", BRANCH, check=False).returncode == 0


def remote_version():
    return git("rev-parse", f"origin/{BRANCH}").stdout.strip() if remote_has_branch() else "none"


def restore():
    LEDGER.parent.mkdir(exist_ok=True)
    BASE.write_text(remote_version())
    if BASE.read_text() == "none":
        print("no state branch yet: first run, starting with an empty ledger")
        return
    data = subprocess.run(["git", "show", f"origin/{BRANCH}:decisions.db"],
                          check=True, capture_output=True).stdout      # bytes: a database is binary
    LEDGER.write_bytes(data)
    print(f"ledger restored ({len(data)} bytes)")


def save():
    if not LEDGER.exists():
        print("nothing to save")
        return
    started_from = BASE.read_text() if BASE.exists() else "none"
    if remote_version() != started_from:
        raise SystemExit("REFUSED: the ledger changed on the remote since this run restored it. "
                         "Run 'restore' again and redo your changes; nothing was overwritten.")
    tmp = tempfile.mkdtemp()
    try:
        if remote_has_branch():
            git("worktree", "add", "-B", BRANCH, tmp, f"origin/{BRANCH}")
        else:
            git("worktree", "add", "--detach", tmp)
            git("checkout", "--orphan", BRANCH, cwd=tmp)
            git("rm", "-rf", "-q", ".", cwd=tmp, check=False)
        shutil.copyfile(LEDGER, pathlib.Path(tmp) / "decisions.db")
        git("add", "decisions.db", cwd=tmp)
        if git("diff", "--cached", "--quiet", cwd=tmp, check=False).returncode == 0:
            print("ledger unchanged, nothing to save")
            return
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
        git(*BOT, "commit", "-q", "-m", f"ledger {stamp}", cwd=tmp)
        git("push", "origin", BRANCH, cwd=tmp)
        print("ledger saved")
    finally:
        git("worktree", "remove", "--force", tmp, check=False)


if __name__ == "__main__":
    {"restore": restore, "save": save}[sys.argv[1]]()
