"""
CI guard for the forecast registry.

    python scripts/check_registry.py [BASE_REF]

1. Verifies hashes, chains, snapshot numbering and immutable fields of forecasts/registry.jsonl, and the full chain of
   forecasts/news_predictions.jsonl (the next-news ledger).
2. If BASE_REF is given (e.g. origin/main), checks that registry.jsonl and resolutions.jsonl were only appended to.
Exit code 1 on any problem.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from meridian import ledger as news_ledger  # noqa: E402
from meridian import registry  # noqa: E402
from meridian.paths import REGISTRY_FILE, REPO_ROOT, RESOLUTIONS_FILE  # noqa: E402


def base_text(ref: str, path: Path) -> str | None:
    rel = path.relative_to(REPO_ROOT).as_posix()
    r = subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=REPO_ROOT, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def main() -> int:
    problems = registry.verify(registry.snapshots(REGISTRY_FILE))
    for i, r in enumerate(registry.resolutions(RESOLUTIONS_FILE), 1):
        if r.get("hash") != registry.record_hash(r):
            problems.append(f"resolutions line {i}: hash mismatch")
    problems += [f"{news_ledger.LEDGER_FILE.name}: {p}" for p in news_ledger.Ledger().verify()]
    if len(sys.argv) > 1:
        for path in (REGISTRY_FILE, RESOLUTIONS_FILE, news_ledger.LEDGER_FILE):
            old = base_text(sys.argv[1], path)
            if old is not None:
                new = path.read_text(encoding="utf-8") if path.exists() else ""
                problems += [f"{path.name}: {p}" for p in registry.check_append_only(old, new)]
    for p in problems:
        print("ERROR", p)
    print("registry OK" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
