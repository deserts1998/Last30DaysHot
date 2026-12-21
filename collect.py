"""Fetch hot lists from every source, rank them, and build the static site.

Usage:
    python collect.py                 # writes ./site/index.html + ./site/data.json
    python collect.py --output dist   # custom output directory
    python collect.py --only juejin,hackernews   # local dev subset
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from snapshots import write_history
from sources import DISABLED_SOURCES, collect_sources

_EN_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "have", "will", "are",
    "was", "were", "you", "your", "new", "how", "why", "what", "when", "who",
    "its", "into", "about", "after", "before", "over", "under", "more", "most",
    "than", "then", "they", "them", "their", "there", "here", "just", "can",
    "could", "should", "would", "not", "but", "has", "had", "been", "being",
    "also", "via", "using", "use", "used", "all", "any", "one", "two", "first",
    "last", "today", "week", "year", "years", "says", "said", "report",
    "reports", "show", "shows", "get", "gets", "got", "make", "makes", "made",
    "out", "off", "per", "our", "his", "her", "she", "him", "own", "now",
    "still", "why", "way", "ways", "may", "might", "must", "does", "did",
    "don", "won", "isn", "are", "the", "a", "an", "as", "at", "by", "or",
    "if", "be", "do", "no", "so", "up", "we", "us", "my", "me", "it", "in",
    "on", "to", "of",
}


def load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines from a local .env without overriding the shell env."""
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"").strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _epoch(iso_value: str) -> int:
    if not iso_value:
        return 0
    try:
        parsed = datetime.fromisoformat(iso_value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return int(parsed.timestamp())
    except (ValueError, TypeError):
        return 0


def _title_tokens(title: str) -> set[str]:
    text = (title or "").lower()
    tokens: set[str] = set()
    for word in re.findall(r"[a-z0-9][a-z0-9+#.-]{2,}", text):
        word = word.strip(".-")
        if len(word) >= 3 and word not in _EN_STOPWORDS:
            tokens.add(word)
    for run in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        for index in range(len(run) - 1):
            tokens.add(run[index : index + 2])
    return tokens


def _token_similarity(left: set[str], right: set[str]) -> float:
    if len(left) < 2 or len(right) < 2:
        return 0.0
    overlap = len(left & right)
    if overlap < 2:
        return 0.0
    jaccard = overlap / len(left | right)
    containment = overlap / min(len(left), len(right))
    if jaccard >= 0.34 or (overlap >= 3 and containment >= 0.55) or (len(left) <= 2 and containment >= 0.66):
        return jaccard + containment
    return 0.0


def build_clusters(items: list[dict[str, Any]], source_order: list[str]) -> list[dict[str, Any]]:
    """Greedy title-token clustering to surface stories crossing multiple sources."""
    ordered = sorted(items, key=lambda it: it.get("seq", 10**9))
    clusters: list[dict[str, Any]] = []
    for item in ordered:
        tokens = _title_tokens(item["title"])
        if len(tokens) < 2:
            continue
        best_cluster: dict[str, Any] | None = None
        best_score = 0.0
        for cluster in clusters:
            score = _token_similarity(tokens, cluster["tokens"])
            if score > best_score:
                best_cluster = cluster
                best_score = score
        if best_cluster is not None:
            best_cluster["items"].append(item)
            best_cluster["tokens"] |= tokens
            best_cluster["sources"].add(item["source"])
        else:
            clusters.append({"items": [item], "tokens": set(tokens), "sources": {item["source"]}})

    order_index = {sid: idx for idx, sid in enumerate(source_order)}
    prepared: list[dict[str, Any]] = []
    for cluster in clusters:
        members = sorted(cluster["items"], key=lambda it: (it.get("rank", 99), it.get("seq", 10**9)))
        seen_keys: set[tuple[str, str]] = set()
        unique_members = []
        for member in members:
            key = (member["source"], member["url"])
            if key in seen_keys:
                continue
            seen_keys.add(key)
            unique_members.append(member)
        source_ids = sorted(
            {m["source"] for m in unique_members},
            key=lambda sid: order_index.get(sid, 999),
        )
        if len(source_ids) < 2:
            continue
        source_names = [
            next(m["source_name"] for m in unique_members if m["source"] == sid)
            for sid in source_ids
        ]
        lead = unique_members[0]
        prepared.append(
            {
                "title": lead["title"],
                "url": lead["url"],
                "sources": source_ids,
                "source_names": source_names,
                "items": [
                    {
                        "source": m["source"],
                        "source_name": m["source_name"],
                        "title": m["title"],
                        "url": m["url"],
                        "container": m.get("container", ""),
                    }
                    for m in unique_members[:8]
                ],
                "size": len(unique_members),
                "_sort": (
                    -len(source_ids),
                    min(it.get("rank", 99) for it in unique_members),
                    -len(unique_members),
                ),
            }
        )

    prepared.sort(key=lambda cluster: cluster["_sort"])
    output: list[dict[str, Any]] = []
    for cluster in prepared[:10]:
        cluster.pop("_sort", None)
        output.append(cluster)
    return output


def build_payload(statuses: list[dict[str, Any]], items: list[dict[str, Any]], elapsed_ms: int) -> dict[str, Any]:
    by_source: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        by_source.setdefault(item["source"], []).append(item)

    active_order = [status["id"] for status in statuses if status["status"] == "ok"]
    max_len = max((len(by_source.get(sid, [])) for sid in active_order), default=0)
    seq = 0
    for rank_index in range(max_len):
        for sid in active_order:
            source_items = by_source.get(sid) or []
            if rank_index < len(source_items):
                seq += 1
                source_items[rank_index]["seq"] = seq

    all_items = sorted(items, key=lambda it: it.get("seq", 10**9))
    for item in all_items:
        item["id"] = f"{item['source']}:{item['rank']}"
        item["published_ts"] = _epoch(item.get("published", ""))
        item.pop("hot", None)

    clusters = build_clusters(all_items, active_order)
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    counts = {"ok": 0, "empty": 0, "error": 0, "skipped": 0}
    for status in statuses:
        counts[status["status"]] = counts.get(status["status"], 0) + 1
    total_items = sum(status.get("count", 0) for status in statuses)
    return {
        "meta": {
            "title": "Last30Days 热点",
            "subtitle": "多信息源热榜聚合 · GitHub Actions 定时更新",
            "generated_at": generated_at,
            "elapsed_ms": elapsed_ms,
            "total_items": total_items,
            "sources_total": len(statuses),
            "sources_ok": counts["ok"],
            "sources_empty": counts["empty"],
            "sources_error": counts["error"],
            "sources_skipped": counts["skipped"],
            "clusters": len(clusters),
        },
        "sources": statuses,
        "items": all_items,
        "clusters": clusters,
        "disabled_sources": DISABLED_SOURCES,
    }


def write_site(payload: dict[str, Any], output_dir: Path, template_path: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    template = template_path.read_text(encoding="utf-8")
    if "__HOTPAGE_DATA__" not in template:
        raise SystemExit("template.html is missing the __HOTPAGE_DATA__ placeholder")
    data_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    data_json = data_json.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    html_text = template.replace("__HOTPAGE_DATA__", data_json)
    (output_dir / "index.html").write_text(html_text, encoding="utf-8")
    (output_dir / "data.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / ".nojekyll").write_text("", encoding="utf-8")


def _print_summary(payload: dict[str, Any]) -> None:
    meta = payload["meta"]
    print(f"Last30Days Hot · {meta['generated_at']} · {meta['elapsed_ms']} ms")
    for status in payload["sources"]:
        label = status["status"].upper().ljust(7)
        line = f"  {label} {status['name']:<16} {status['count']:>3} 条  {status['duration_ms']:>5} ms"
        if status.get("error"):
            line += f"  {status['error'][:130]}"
        print(line)
    print(
        f"Sources: {meta['sources_ok']} ok / {meta['sources_error']} error / "
        f"{meta['sources_skipped']} skipped / {meta['sources_empty']} empty · "
        f"{meta['total_items']} items · {meta['clusters']} cross-source clusters"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch multi-source hot lists and build a static page")
    parser.add_argument("--output", default="site", help="Output directory for the generated site (default: site)")
    parser.add_argument("--only", default="", help="Comma-separated source ids (local dev subset)")
    parser.add_argument("--max-workers", type=int, default=8, help="Concurrent fetch workers (default: 8)")
    parser.add_argument("--history-dir", default="", help="Persistent snapshot directory (default: <output>/history)")
    parser.add_argument("--retention-days", type=int, default=14, help="Days of snapshots to keep (default: 14)")
    parser.add_argument("--no-snapshot", action="store_true", help="Do not record a new snapshot (mirror existing history only)")
    parser.add_argument("--no-write", action="store_true", help="Fetch and print summary only")
    args = parser.parse_args(argv)
    if args.retention_days < 1:
        raise SystemExit("--retention-days must be >= 1")

    load_dotenv(Path(__file__).with_name(".env"))
    started = time.monotonic()
    only = [part.strip() for part in args.only.split(",") if part.strip()] or None
    statuses, items = collect_sources(only=only, max_workers=args.max_workers)
    elapsed_ms = int((time.monotonic() - started) * 1000)
    payload = build_payload(statuses, items, elapsed_ms)

    _print_summary(payload)
    if not args.no_write:
        output_dir = Path(args.output).resolve()
        write_site(payload, output_dir, Path(__file__).with_name("template.html"))
        print(f"Wrote {output_dir / 'index.html'}")
        print(f"Wrote {output_dir / 'data.json'}")
        history_dir = Path(args.history_dir).resolve() if args.history_dir else output_dir / "history"
        history = write_history(
            payload,
            output_dir,
            history_dir=history_dir,
            retention_days=args.retention_days,
            record=not args.no_snapshot,
        )
        if history["snapshot_file"]:
            print(f"Snapshot: {history['snapshot_file']}")
        print(
            f"History: {history['snapshot_count']} snapshots retained "
            f"(retention {history['retention_days']}d, pruned {history['pruned']})"
        )
        print(f"Wrote {Path(history['output_history_dir']) / 'index.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
