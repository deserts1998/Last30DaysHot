"""Standalone stdlib linter for plain-text article drafts in drafts/."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

BANNED_ENDINGS = ("你怎么看", "评论区聊聊", "欢迎留言")
URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
MD_LINK_RE = re.compile(r"\[[^\]]+\]\([^)]+\)")
MD_HEADING_RE = re.compile(r"(?m)^\s*#{1,6}\s")
MD_QUOTE_RE = re.compile(r"(?m)^\s*>\s")


def extract_section(text: str, label: str) -> str:
    pattern = rf"【{re.escape(label)}】\s*\n(.*?)(?=\n\s*【|\Z)"
    m = re.search(pattern, text, re.DOTALL)
    return m.group(1).strip() if m else ""


def lint_file(path: Path) -> tuple[list[str], list[str]]:
    hard_errors: list[str] = []
    warnings: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:
        hard_errors.append(f"encoding/read error: {exc}")
        return hard_errors, warnings
    if not text.strip():
        hard_errors.append("empty file")
        return hard_errors, warnings
    if path.name.endswith("-toutiao.txt"):
        title = extract_section(text, "标题")
        if title:
            first_line = title.splitlines()[0].strip()
            if len(first_line) > 30:
                warnings.append(f"Toutiao 【标题】 length {len(first_line)} > 30: {first_line}")
        else:
            warnings.append("missing 【标题】 section")
        alts = extract_section(text, "备选标题")
        for line in alts.splitlines():
            cleaned = re.sub(r"^\s*\d+[.、]\s*", "", line).strip()
            if cleaned and len(cleaned) > 30:
                warnings.append(f"Toutiao alt title length {len(cleaned)} > 30: {cleaned}")
        abstract = extract_section(text, "摘要")
        if abstract:
            abs_len = len(re.sub(r"\s+", "", abstract))
            if abs_len < 60 or abs_len > 100:
                warnings.append(f"【摘要】 length {abs_len} outside 60-100")
    if "**" in text:
        warnings.append("contains Markdown bold '**'")
    if MD_HEADING_RE.search(text):
        warnings.append("contains Markdown heading '#'")
    if MD_QUOTE_RE.search(text):
        warnings.append("contains Markdown blockquote '>'")
    if MD_LINK_RE.search(text):
        warnings.append("contains Markdown link '[]()'")
    for phrase in BANNED_ENDINGS:
        if phrase in text:
            warnings.append(f"contains banned engagement phrase '{phrase}'")
    if URL_RE.search(text):
        warnings.append("contains raw URL (http or https) inside .txt")
    return hard_errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint Last30DaysHot plain-text drafts.")
    parser.add_argument("--drafts-dir", default="drafts")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)
    drafts_dir = Path(args.drafts_dir)
    if not drafts_dir.exists():
        print(f"No drafts directory found at {drafts_dir}; skipping.")
        return 0
    files = sorted(p for p in drafts_dir.glob("*.txt") if p.is_file())
    total_errors = 0
    total_warnings = 0
    for path in files:
        errors, warnings = lint_file(path)
        for err in errors:
            print(f"[ERROR] {path}: {err}")
            total_errors += 1
        for warn in warnings:
            print(f"[WARN]  {path}: {warn}")
            total_warnings += 1
    print(f"Checked {len(files)} .txt drafts: {total_errors} error(s), {total_warnings} warning(s).")
    if total_errors > 0 or (args.strict and total_warnings > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
