"""
Append-only, hash-chained forecast registry.

forecasts/registry.jsonl     one JSON object per line = one forecast snapshot
forecasts/resolutions.jsonl  one JSON object per line = one resolution

Integrity rules (enforced by tests and by scripts/check_registry.py in CI):
  1. Lines are only ever appended. Existing lines are never edited or deleted.
  2. Each snapshot stores `prev_hash` (hash of the previous snapshot of the same forecast) and its own `hash`
     (SHA-256 of the canonical JSON of the record without `hash`). A broken chain fails the build.
  3. A forecast's question, resolution criteria and deadline never change after snapshot 1.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from meridian.paths import REGISTRY_FILE, RESOLUTIONS_FILE

IMMUTABLE_FIELDS = ("question", "resolution_criteria", "resolution_deadline", "resolution_source", "horizon",
                    "tier", "type")


def canonical(record: dict) -> str:
    body = {k: v for k, v in record.items() if k != "hash"}
    return json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def record_hash(record: dict) -> str:
    return hashlib.sha256(canonical(record).encode("utf-8")).hexdigest()


def read_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def snapshots(path: Path = REGISTRY_FILE) -> list[dict]:
    return read_lines(path)


def resolutions(path: Path = RESOLUTIONS_FILE) -> list[dict]:
    return read_lines(path)


def latest_by_id(rows: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in rows:
        out[r["forecast_id"]] = r
    return out


def next_id(rows: list[dict], year: int) -> str:
    prefix = f"MER-{year}-"
    nums = [int(r["forecast_id"].split("-")[-1]) for r in rows if r["forecast_id"].startswith(prefix)]
    return f"{prefix}{(max(nums) + 1 if nums else 1):04d}"


def _append(path: Path, record: dict) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    record["hash"] = record_hash(record)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return record


def append_snapshot(record: dict, path: Path = REGISTRY_FILE, now: datetime | None = None) -> dict:
    """Append a snapshot. Fills snapshot number, previous probability, prev_hash and created_at."""
    rows = snapshots(path)
    prev = latest_by_id(rows).get(record["forecast_id"])
    if prev:
        for k in IMMUTABLE_FIELDS:
            if prev.get(k) != record.get(k):
                raise ValueError(f"{record['forecast_id']}: field {k!r} cannot change after the first snapshot")
    record = dict(record)
    record["snapshot"] = (prev["snapshot"] + 1) if prev else 1
    record["previous_probability"] = prev.get("probability") if prev else None
    record["prev_hash"] = prev["hash"] if prev else None
    record["created_at"] = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    return _append(path, record)


def append_resolution(record: dict, path: Path = RESOLUTIONS_FILE, now: datetime | None = None) -> dict:
    rows = resolutions(path)
    if any(r["forecast_id"] == record["forecast_id"] for r in rows):
        raise ValueError(f"{record['forecast_id']} is already resolved")
    if record.get("outcome") not in (0, 1, "annulled"):
        raise ValueError("outcome must be 1, 0 or 'annulled'")
    record = dict(record)
    record["recorded_at"] = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    return _append(path, record)


def verify(rows: list[dict]) -> list[str]:
    """Check hashes, chains, snapshot numbering and immutable fields. Returns problems found."""
    errors = []
    last: dict[str, dict] = {}
    for i, r in enumerate(rows, 1):
        if r.get("hash") != record_hash(r):
            errors.append(f"line {i}: hash mismatch for {r.get('forecast_id')}")
        prev = last.get(r.get("forecast_id"))
        if "snapshot" in r:
            expected = (prev["snapshot"] + 1) if prev else 1
            if r["snapshot"] != expected:
                errors.append(f"line {i}: {r['forecast_id']} snapshot {r['snapshot']} (expected {expected})")
            if r.get("prev_hash") != (prev["hash"] if prev else None):
                errors.append(f"line {i}: {r['forecast_id']} broken chain")
            if prev:
                for k in IMMUTABLE_FIELDS:
                    if prev.get(k) != r.get(k):
                        errors.append(f"line {i}: {r['forecast_id']} changed immutable field {k}")
            last[r["forecast_id"]] = r
    return errors


def check_append_only(old_text: str, new_text: str) -> list[str]:
    """Every line of the old file must still be present, unchanged and in order, at the start of the new file."""
    old = [l for l in old_text.splitlines() if l.strip()]
    new = [l for l in new_text.splitlines() if l.strip()]
    if len(new) < len(old):
        return [f"{len(old) - len(new)} line(s) were removed"]
    return [f"line {i + 1} was modified" for i, (a, b) in enumerate(zip(old, new)) if a != b]
