"""Fail if staged or tracked files contain likely secrets.  python scripts/scan_secrets.py [--staged]"""
import re
import subprocess
import sys

PATTERNS = [r"ghp_[A-Za-z0-9]{20,}", r"github_pat_[A-Za-z0-9_]{20,}", r"gsk_[A-Za-z0-9]{20,}",
            r"sk-[A-Za-z0-9_-]{20,}", r"AKIA[0-9A-Z]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"]
FORBIDDEN_PATHS = [r"(^|/)\.env$", r"(^|/)rough_notes", r"\.db$", r"\.sqlite3?$"]


def main() -> int:
    if "--staged" in sys.argv:
        text = subprocess.run(["git", "diff", "--cached", "-U0"], capture_output=True, text=True).stdout
        files = subprocess.run(["git", "diff", "--cached", "--name-only"], capture_output=True, text=True).stdout
    else:
        files = subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout
        text = subprocess.run(["git", "grep", "-I", "-h", "-E", "|".join(PATTERNS)],
                              capture_output=True, text=True).stdout
    hits = [m.group(0)[:12] + "…" for p in PATTERNS for m in re.finditer(p, text)]
    bad = [f for f in files.splitlines() if any(re.search(p, f) for p in FORBIDDEN_PATHS)]
    for h in hits:
        print("possible secret:", h)
    for f in bad:
        print("forbidden file:", f)
    return 1 if hits or bad else 0


if __name__ == "__main__":
    sys.exit(main())
