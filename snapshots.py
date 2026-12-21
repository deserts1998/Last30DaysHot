"""Persistent per-run hot-list snapshots for cross-day analysis.

Each run writes one compact JSON snapshot named by its UTC generation time
(``2026-12-21T07-45-58Z.json``) and updates ``index.json``. Snapshots older
than ``retention_days`` are pruned from the history directory, and the same
retained set is mirrored into ``<output>/history`` so GitHub Pages serves the
rolling window at ``/history/``.

The snapshot schema keeps the fields needed for future cross-day joins:
source, title, url, author, container, published timestamp, engagement
metrics (display strings), tags, summary and per-run cross-source clusters.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SNAPSHOT_SCHEMA = "last30dayshot.snapshot.v1"
HISTORY_SCHEMA = "last30dayshot.history.v1"
SNAPSHOT_FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z)\.json$")

_ITEM_FIELDS = (
    "source",
    "source_name",
    "rank",
    "seq",
    "title",
    "url",
    "discuss_url",
    "author",
    "container",
    "published",
    "published_ts",
    "metrics",
    "summary",
    "tags",
)
_META_FIELDS = (
    "title",
    "subtitle",
    "total_items",
    "sources_total",
    "sources_ok",
    "sources_empty",
    "sources_error",
    "sources_skipped",
    "clusters",
    "elapsed_ms",
)
_SOURCE_FIELDS = ("id", "name", "kind", "status", "count", "duration_ms")


def _iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_iso(value: Any) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def snapshot_filename(generated_at: Any, fallback: datetime) -> str:
    dt = _parse_iso(generated_at) or fallback
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ") + ".json"


def _snapshot_time_from_filename(filename: str) -> datetime | None:
    match = SNAPSHOT_FILE_RE.match(filename)
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y-%m-%dT%H-%M-%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def build_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    """Trim the full page payload to the stable snapshot schema."""
    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    items: list[dict[str, Any]] = []
    for raw in payload.get("items") or []:
        if not isinstance(raw, dict):
            continue
        item = {field: raw.get(field) for field in _ITEM_FIELDS}
        if item["metrics"] is None:
            item["metrics"] = []
        if item["tags"] is None:
            item["tags"] = []
        items.append(item)
    sources: list[dict[str, Any]] = []
    for raw in payload.get("sources") or []:
        if not isinstance(raw, dict):
            continue
        sources.append({field: raw.get(field) for field in _SOURCE_FIELDS})
    clusters = payload.get("clusters")
    return {
        "schema": SNAPSHOT_SCHEMA,
        "generated_at": str(meta.get("generated_at") or ""),
        "meta": {field: meta.get(field) for field in _META_FIELDS if field in meta},
        "sources": sources,
        "items": items,
        "clusters": clusters if isinstance(clusters, list) else [],
    }


def _index_entry(filename: str, data: dict[str, Any], ts: datetime) -> dict[str, Any]:
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    items = data.get("items") if isinstance(data.get("items"), list) else []
    clusters = data.get("clusters") if isinstance(data.get("clusters"), list) else []
    return {
        "file": filename,
        "generated_at": str(data.get("generated_at") or _iso(ts)),
        "items": meta.get("total_items", len(items)),
        "clusters": meta.get("clusters", len(clusters)),
        "sources_ok": meta.get("sources_ok", 0),
        "sources_error": meta.get("sources_error", 0),
        "sources_skipped": meta.get("sources_skipped", 0),
    }


def _copy_mirror(history_dir: Path, output_dir: Path, names: list[str]) -> Path:
    out_history = (output_dir / "history").resolve()
    hist_resolved = history_dir.resolve()
    if out_history != hist_resolved:
        if out_history.exists():
            shutil.rmtree(out_history)
        out_history.mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copy2(history_dir / name, out_history / name)
    return out_history


def write_history(
    payload: dict[str, Any],
    output_dir: Path,
    *,
    history_dir: Path | None = None,
    retention_days: int = 14,
    record: bool = True,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Record a snapshot, prune snapshots older than retention_days, write index.

    When ``record`` is False (debug runs), no snapshot is written or pruned;
    existing history is only indexed and mirrored to ``<output>/history``.
    """
    output_dir = Path(output_dir)
    history_dir = Path(history_dir) if history_dir else output_dir / "history"
    history_dir.mkdir(parents=True, exist_ok=True)
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    current = current.astimezone(timezone.utc)
    retention_days = max(1, int(retention_days))
    cutoff = current - timedelta(days=retention_days)

    new_name: str | None = None
    snapshot: dict[str, Any] | None = None
    snapshot_ts: datetime | None = None
    if record:
        snapshot = build_snapshot(payload)
        snapshot_ts = _parse_iso(snapshot.get("generated_at")) or current
        snapshot["generated_at"] = _iso(snapshot_ts)
        new_name = snapshot_filename(snapshot["generated_at"], current)

    entries: dict[str, dict[str, Any]] = {}
    pruned = 0
    for path in sorted(history_dir.iterdir()):
        if not path.is_file() or path.name == "index.json":
            continue
        ts = _snapshot_time_from_filename(path.name)
        if ts is None:
            continue
        if record and ts < cutoff:
            try:
                path.unlink()
                pruned += 1
            except OSError as exc:
                print(f"[snapshots] Could not prune {path.name}: {exc}", file=sys.stderr)
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            print(f"[snapshots] Skipping unreadable snapshot {path.name}: {exc}", file=sys.stderr)
            continue
        if not isinstance(data, dict):
            continue
        entries[path.name] = _index_entry(path.name, data, ts)

    if record and snapshot is not None and new_name is not None and snapshot_ts is not None:
        (history_dir / new_name).write_text(
            json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        entries[new_name] = _index_entry(new_name, snapshot, snapshot_ts)

    ordered = sorted(entries)
    snapshot_entries = [entries[name] for name in ordered]
    index = {
        "schema": HISTORY_SCHEMA,
        "updated_at": _iso(current),
        "retention_days": retention_days,
        "snapshot_count": len(snapshot_entries),
        "first_snapshot_at": snapshot_entries[0]["generated_at"] if snapshot_entries else None,
        "last_snapshot_at": snapshot_entries[-1]["generated_at"] if snapshot_entries else None,
        "snapshots": snapshot_entries,
    }
    (history_dir / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    out_history = _copy_mirror(history_dir, output_dir, [*ordered, "index.json"])
    return {
        "snapshot_file": new_name,
        "snapshot_count": len(snapshot_entries),
        "pruned": pruned,
        "retention_days": retention_days,
        "history_dir": str(history_dir),
        "output_history_dir": str(out_history),
        "first_snapshot_at": index["first_snapshot_at"],
        "last_snapshot_at": index["last_snapshot_at"],
    }
