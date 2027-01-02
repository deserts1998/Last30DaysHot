"""Dry-run-by-default monthly archival helper for drafts/."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2})-\d{2}-")


def plan_archive(drafts_dir: Path, keep_month: str) -> list[tuple[Path, Path]]:
    moves: list[tuple[Path, Path]] = []
    if not drafts_dir.exists():
        return moves
    for path in sorted(drafts_dir.iterdir()):
        if not path.is_file():
            continue
        m = DATE_PREFIX_RE.match(path.name)
        if not m:
            continue
        month = m.group(1)
        if month < keep_month:
            moves.append((path, drafts_dir / "archive" / month / path.name))
    return moves


def main(argv: list[str] | None = None) -> int:
    default_keep = datetime.now(timezone.utc).strftime("%Y-%m")
    parser = argparse.ArgumentParser(description="Archive older drafts by month (dry-run by default).")
    parser.add_argument("--drafts-dir", default="drafts")
    parser.add_argument("--keep-month", default=default_keep)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    moves = plan_archive(Path(args.drafts_dir), args.keep_month)
    if not moves:
        print(f"Nothing to archive older than {args.keep_month}.")
        return 0
    for src, dst in moves:
        print(f"[{'MOVE' if args.apply else 'DRY-RUN'}] {src} -> {dst}")
        if args.apply:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
    print(f"{'Archived' if args.apply else 'Would archive'} {len(moves)} file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
