# Workflow, Archival & Maintenance Conventions

## 1. Single Source of Truth (Preventing Doc Drift)
- **`AGENTS.md`**: Operational checklist, channel routing (`一题一平台`, `同源两稿` rules), and agent execution workflow.
- **`docs/WRITING_STYLE_GUIDE.md`**: Detailed writing style, Templates A–G, image guidelines, and reference breakdowns.
- When changing a rule (e.g., title cap or template length), update `docs/WRITING_STYLE_GUIDE.md` first and reference it concisely from `AGENTS.md` rather than duplicating full paragraphs.

## 2. Monthly Archival Convention for `drafts/`
- Keep only the current active month (`YYYY-MM`) in the root of `drafts/`.
- Older drafts move to `drafts/archive/YYYY-MM/` (no files are deleted automatically).
- Preview archival moves safely (dry-run by default):
  `python3 scripts/archive_drafts.py --keep-month 2027-01`
- Apply only after review:
  `python3 scripts/archive_drafts.py --keep-month 2027-01 --apply`

## 3. Automated Checks (`scripts/lint_drafts.py` & CI)
- `.github/workflows/ci.yml` runs `unittest` and `scripts/lint_drafts.py` on PRs and pushes without modifying `pages.yml`.
- Default lint mode is warn-only for historical style findings while strictly failing on syntax/encoding/empty-file errors.

## 4. Planned `sources.py` Modular Split (1,912 lines)
Safe local refactor plan (keeping `sources.py` as a thin compatibility shim re-exporting `FETCHERS`, `DISABLED_SOURCES`, `source_status`, `collect_sources`, `SourceError`, `SourceSkipped`):
- `sources_pkg/core.py` — HTTP, text/URL/date helpers, `make_item`, `_finalize` (lines 52–362)
- `sources_pkg/apis.py` — HN, Lobsters, V2EX, Juejin, DEV, Polymarket, Bluesky (APIs)
- `sources_pkg/feeds.py` — Techmeme, Google News RSS, arXiv, `_xml_fromstring`
- `sources_pkg/scraped.py` — GitHub Trending, Telegram (`_TelegramParser`)
- `sources_pkg/optional.py` — StockTwits, Digg, YouTube, X (Apify)
- `sources_pkg/registry.py` — `FETCHERS`, `DISABLED_SOURCES`, `source_status`, `collect_sources`
