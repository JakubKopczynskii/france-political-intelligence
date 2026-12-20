"""Append-only, hash-chained ledger of next-news predictions (forecasts/news_predictions.jsonl).

One file, one chain: every line stores `seq`, `prev_hash` (hash of the line before it) and its own `hash`. Record types:

  model_version  name, version, configuration and its hash. A version can be registered once; changing its configuration
                 under the same version is refused, so a model cannot be silently altered.
  prediction     the forecast exactly as generated (target definition, probability or full scenario distribution, window,
                 evidence at that time, reference-class sizes, model version, explanation). Never edited.
  update         a new probability for an existing prediction with the reason and the new evidence. The original stays.
  evaluation     the outcome decision (occurred / partially_occurred / not_observed_by_expiry / inconclusive /
                 cancelled_or_invalidated) with evidence and the date the outcome became known. Append-only: a later
                 evaluation supersedes an earlier one in the "latest" view but never erases it.
  review         manual adjudication or cancellation with who/why.
  heartbeat      one per publishing day per company: how many stories the feeds yielded. Used to judge whether a window
                 with no match is meaningful (coverage) or just unobserved.

Rules (enforced by `verify` and scripts/check_registry.py):
  1. lines are only appended; 2. hashes and the chain must verify; 3. prediction ids are unique; 4. updates, evaluations
  and reviews refer to an earlier prediction; 5. predictions refer to a registered model version with the same config hash;
  6. probabilities are valid (0 < p < 1, or a distribution summing to 1); 7. creation <= start < expiry.
`as_of(t)` rebuilds the ledger as it stood at time t, so a historical prediction can be seen as it was originally made.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from meridian import registry
from meridian.paths import FORECAST_DIR

LEDGER_FILE = FORECAST_DIR / "news_predictions.jsonl"
STATUSES = ("pending", "occurred", "partially_occurred", "not_observed_by_expiry", "inconclusive", "cancelled_or_invalidated")
RESOLVED = ("occurred", "partially_occurred", "not_observed_by_expiry")
REQUIRED_PREDICTION = ("prediction_id", "company", "trigger_id", "target", "target_definition", "horizon", "forecast_start",
                       "forecast_expiry", "evidence", "model_name", "model_version", "explanation", "grades", "reference_class")


def now_iso(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")


def config_hash(config: dict) -> str:
    return hashlib.sha256(json.dumps(config, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:16]


def prediction_id(company: str, trigger_id: str, target: str, horizon: str, model_version: str) -> str:
    """Reproducible identity: the same trigger, company, target, window and model always give the same id."""
    raw = "|".join([company, trigger_id, target, horizon, model_version])
    return "NP-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


class LedgerError(ValueError):
    pass


class Ledger:
    def __init__(self, path: Path | None = None):
        import os
        env = os.environ.get("MERIDIAN_LEDGER_FILE")      # tests and dry runs; the real ledger is the default
        self.path = Path(path) if path else Path(env) if env else LEDGER_FILE

    # ---------------------------------------------------------------- reading
    def rows(self) -> list[dict]:
        return registry.read_lines(self.path)

    def of_type(self, kind: str, rows: list[dict] | None = None) -> list[dict]:
        return [r for r in (rows if rows is not None else self.rows()) if r["type"] == kind]

    def predictions(self) -> dict[str, dict]:
        return {r["prediction_id"]: r for r in self.of_type("prediction")}

    def latest_status(self, pid: str, rows: list[dict] | None = None) -> dict:
        ev = [r for r in self.of_type("evaluation", rows) if r["prediction_id"] == pid]
        rv = [r for r in self.of_type("review", rows) if r["prediction_id"] == pid]
        last = max(ev + rv, key=lambda r: r["seq"], default=None)
        return {"status": last["status"] if last else "pending", "record": last}

    def latest_probability(self, pid: str, rows: list[dict] | None = None) -> dict:
        ups = [r for r in self.of_type("update", rows) if r["prediction_id"] == pid]
        if ups:
            u = max(ups, key=lambda r: r["seq"])
            return {"probability": u.get("probability"), "distribution": u.get("distribution"), "update_seq": u["seq"]}
        p = self.predictions().get(pid) if rows is None else {r["prediction_id"]: r for r in self.of_type("prediction", rows)}.get(pid)
        return {"probability": p.get("probability"), "distribution": p.get("distribution"), "update_seq": None}

    def as_of(self, when: str) -> list[dict]:
        """The ledger as it stood at `when` (ISO time): only records created at or before it."""
        return [r for r in self.rows() if r["created_at"] <= when]

    # ---------------------------------------------------------------- writing
    def _append(self, record: dict, now: datetime | None) -> dict:
        rows = self.rows()
        record = dict(record)
        record["seq"] = len(rows) + 1
        record["prev_hash"] = rows[-1]["hash"] if rows else None
        record["created_at"] = now_iso(now)
        record["hash"] = registry.record_hash(record)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        return record

    def register_model(self, name: str, version: str, config: dict, description: str, now: datetime | None = None) -> dict:
        h = config_hash(config)
        for r in self.of_type("model_version"):
            if r["name"] == name and r["version"] == version:
                if r["config_hash"] != h:
                    raise LedgerError(f"model {name} {version} is already registered with a different configuration; use a new version")
                return r
        return self._append({"type": "model_version", "name": name, "version": version, "config": config, "config_hash": h,
                             "description": description}, now)

    def add_prediction(self, rec: dict, now: datetime | None = None) -> dict | None:
        """Append a prediction. Returns None (and writes nothing) if this prediction id already exists: reruns are idempotent."""
        self._check_prediction(rec)
        if rec["prediction_id"] in self.predictions():
            return None
        return self._append({"type": "prediction", **rec}, now)

    def add_update(self, prediction_id: str, probability: float | None, distribution: dict | None, reason: str, evidence: list,
                   model_version: str, now: datetime | None = None) -> dict:
        p = self._require(prediction_id)
        self._check_prob(probability, distribution, p)
        if not reason:
            raise LedgerError("an update needs a reason")
        return self._append({"type": "update", "prediction_id": prediction_id, "probability": probability,
                             "distribution": distribution, "reason": reason, "evidence": evidence,
                             "model_version": model_version, "original_probability": p.get("probability")}, now)

    def add_evaluation(self, prediction_id: str, status: str, evidence: list, outcome_event_date: str | None,
                       outcome_known_at: str | None, method: str, notes: str = "", coverage: dict | None = None,
                       extra: dict | None = None, now: datetime | None = None) -> dict:
        self._require(prediction_id)
        if status not in STATUSES or status == "pending":
            raise LedgerError(f"bad evaluation status {status}")
        return self._append({"type": "evaluation", "prediction_id": prediction_id, "status": status, "evidence": evidence,
                             "outcome_event_date": outcome_event_date, "outcome_known_at": outcome_known_at, "method": method,
                             "notes": notes, "coverage": coverage, "extra": extra or {}}, now)

    def add_review(self, prediction_id: str, status: str, reviewer: str, reason: str, evidence: list | None = None,
                   now: datetime | None = None) -> dict:
        self._require(prediction_id)
        if status not in STATUSES or status == "pending":
            raise LedgerError(f"bad review status {status}")
        if not reviewer or not reason:
            raise LedgerError("a review needs a reviewer and a reason")
        return self._append({"type": "review", "prediction_id": prediction_id, "status": status, "reviewer": reviewer,
                             "reason": reason, "evidence": evidence or []}, now)

    def add_heartbeat(self, day: str, stories_by_company: dict, feeds_ok: int, feeds_total: int, now: datetime | None = None) -> dict | None:
        if any(r["day"] == day for r in self.of_type("heartbeat")):
            return None
        return self._append({"type": "heartbeat", "day": day, "stories_by_company": stories_by_company,
                             "feeds_ok": feeds_ok, "feeds_total": feeds_total}, now)

    # ---------------------------------------------------------------- validation
    def _require(self, pid: str) -> dict:
        p = self.predictions().get(pid)
        if p is None:
            raise LedgerError(f"unknown prediction {pid}")
        return p

    @staticmethod
    def _check_prob(probability, distribution, ref: dict | None = None) -> None:
        if distribution is not None:
            vals = list(distribution.values())
            if not vals or any(not (0 < v < 1) for v in vals) or abs(sum(vals) - 1) > 1e-6:
                raise LedgerError("a scenario distribution must have probabilities in (0,1) that sum to 1")
        elif probability is None or not (0 < probability < 1):
            raise LedgerError("probability must be strictly between 0 and 1")

    def _check_prediction(self, rec: dict) -> None:
        for k in REQUIRED_PREDICTION:
            if rec.get(k) in (None, "", [], {}):
                raise LedgerError(f"prediction is missing {k}")
        self._check_prob(rec.get("probability"), rec.get("distribution"))
        if not (rec["forecast_start"] < rec["forecast_expiry"]):
            raise LedgerError("forecast_expiry must be after forecast_start")
        mv = [r for r in self.of_type("model_version") if r["name"] == rec["model_name"] and r["version"] == rec["model_version"]]
        if not mv:
            raise LedgerError(f"model {rec['model_name']} {rec['model_version']} is not registered")
        if rec.get("model_config_hash") != mv[0]["config_hash"]:
            raise LedgerError("prediction does not carry the registered configuration hash of its model version")

    def verify(self, rows: list[dict] | None = None) -> list[str]:
        rows = rows if rows is not None else self.rows()
        errors, ids, models, prev = [], set(), {}, None
        for i, r in enumerate(rows, 1):
            if r.get("hash") != registry.record_hash(r):
                errors.append(f"line {i}: hash mismatch")
            if r.get("seq") != i:
                errors.append(f"line {i}: seq {r.get('seq')} (expected {i})")
            if r.get("prev_hash") != (prev["hash"] if prev else None):
                errors.append(f"line {i}: broken chain")
            prev = r
            t = r.get("type")
            if t == "model_version":
                key = (r["name"], r["version"])
                if key in models and models[key] != r["config_hash"]:
                    errors.append(f"line {i}: model {key} re-registered with a different configuration")
                models[key] = r["config_hash"]
            elif t == "prediction":
                if r["prediction_id"] in ids:
                    errors.append(f"line {i}: duplicate prediction id {r['prediction_id']}")
                ids.add(r["prediction_id"])
                if models.get((r["model_name"], r["model_version"])) != r.get("model_config_hash"):
                    errors.append(f"line {i}: model version/config does not match registration")
                try:
                    self._check_prob(r.get("probability"), r.get("distribution"))
                except LedgerError as e:
                    errors.append(f"line {i}: {e}")
                if not r["forecast_start"] < r["forecast_expiry"]:
                    errors.append(f"line {i}: window")
            elif t in ("update", "evaluation", "review"):
                if r["prediction_id"] not in ids:
                    errors.append(f"line {i}: {t} refers to an unknown or later prediction")
            elif t != "heartbeat":
                errors.append(f"line {i}: unknown record type {t}")
        return errors
