"""Hot-list fetchers modeled on last30days-skill's source integrations.

Each fetcher returns a list of normalized item dicts and raises SourceSkipped
(when an optional credential or CLI is absent) or SourceError / any exception
on failure. The runner isolates every source so one broken upstream never takes
the whole page down.

Endpoints and parsing strategies follow the corresponding modules in
mvanhorn/last30days-skill (lib/hackernews.py, reddit_listing.py, juejin.py,
v2ex.py, devto.py, polymarket.py, bluesky.py, arxiv.py, techmeme.py, digg.py,
github.py, news_rss.py, youtube_yt.py), trimmed down to topic-less hot lists.
"""

from __future__ import annotations

import base64
import html
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any
from xml.etree import ElementTree as ET

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 Last30DaysHot/1.0"
)
MAX_RESPONSE_BYTES = 12 * 1024 * 1024


class SourceError(RuntimeError):
    """A source failed to fetch or parse."""


class SourceSkipped(SourceError):
    """A source is optional and not configured in this run."""


# --------------------------------------------------------------------------- #
# Small shared helpers
# --------------------------------------------------------------------------- #


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = html.unescape(str(value))
    return " ".join(text.replace("\u00a0", " ").split())


def _strip_tags(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return _clean_text(text)


def _truncate(text: str, limit: int) -> str:
    text = _clean_text(text)
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _first_int(text: str) -> int:
    match = re.search(r"\d[\d,]*", text or "")
    if not match:
        return 0
    try:
        return int(match.group(0).replace(",", ""))
    except ValueError:
        return 0


def _to_int(value: Any, default: int = 0) -> int:
    try:
        if isinstance(value, bool):
            return default
        return max(0, int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return default


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if isinstance(value, bool):
            return default
        return max(0.0, float(value))
    except (TypeError, ValueError, OverflowError):
        return default


def fmt_int(value: Any) -> str:
    return f"{_to_int(value):,}"


def fmt_money(value: float) -> str:
    value = _to_float(value)
    if value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.1f}B"
    if value >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"${value / 1_000:.1f}K"
    return f"${value:,.0f}"


def _iso_date(value: Any) -> str:
    """Best-effort ISO-8601 UTC timestamp from epoch numbers or date strings."""
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return ""
    if isinstance(value, (int, float)):
        try:
            return (
                datetime.fromtimestamp(float(value), tz=timezone.utc)
                .replace(microsecond=0)
                .isoformat()
                .replace("+00:00", "Z")
            )
        except (ValueError, OSError, OverflowError):
            return ""
    text = str(value).strip()
    if not text:
        return ""
    if re.fullmatch(r"\d{9,}(?:\.\d+)?", text):
        return _iso_date(float(text))
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except ValueError:
        pass
    try:
        parsed = parsedate_to_datetime(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except (TypeError, ValueError, OverflowError):
        return ""


def _safe_url(url: Any) -> str:
    text = str(url or "").strip()
    if not text:
        return ""
    try:
        parts = urllib.parse.urlsplit(text)
    except ValueError:
        return ""
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return ""
    return text


def _host_path(url: str) -> str:
    """URL without query/fragment, safe to include in error messages."""
    try:
        parts = urllib.parse.urlsplit(url)
        return f"{parts.netloc}{parts.path}"
    except ValueError:
        return "request"


def _error_detail(exc: BaseException) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code} {exc.reason}".strip()
    if isinstance(exc, urllib.error.URLError):
        return f"network error: {exc.reason}"
    text = str(exc) or type(exc).__name__
    return _truncate(text, 220)


def _retry_after_seconds(value: Any, default: float = 1.0) -> float:
    if not value:
        return default
    try:
        delay = float(str(value).strip())
    except (TypeError, ValueError):
        try:
            parsed = parsedate_to_datetime(str(value))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            delay = (parsed - datetime.now(timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return default
    return max(0.0, delay) if delay == delay else default


def http_get(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
    attempts: int = 2,
    accept: str = "*/*",
) -> str:
    """GET a URL and return decoded text, with bounded retries."""
    attempts = max(1, int(attempts))
    req_headers = {"User-Agent": USER_AGENT, "Accept": accept, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
    if headers:
        req_headers.update(headers)
    last_error: BaseException | None = None
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers=req_headers, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise SourceError(f"{_host_path(url)} response too large")
                charset = resp.headers.get_content_charset() or "utf-8"
                return raw.decode(charset, errors="replace")
        except urllib.error.HTTPError as exc:
            last_error = exc
            retryable = exc.code == 429 or 500 <= exc.code < 600
            if not retryable or attempt == attempts - 1:
                raise SourceError(_error_detail(exc)) from exc
            wait = 0.8 * (attempt + 1)
            if exc.code == 429:
                header = exc.headers.get("Retry-After") if exc.headers is not None else None
                wait = max(wait, _retry_after_seconds(header, default=wait))
                if wait > 10:
                    raise SourceError(_error_detail(exc)) from exc
            time.sleep(wait)
            continue
        except SourceError:
            raise
        except Exception as exc:  # URLError, timeout, connection reset, OSError...
            last_error = exc
            if attempt == attempts - 1:
                raise SourceError(_error_detail(exc)) from exc
        time.sleep(0.8 * (attempt + 1))
    raise SourceError(_error_detail(last_error or RuntimeError("request failed")))


def http_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
    attempts: int = 2,
) -> Any:
    text = http_get(url, headers=headers, timeout=timeout, attempts=attempts, accept="application/json")
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError) as exc:
        raise SourceError("invalid JSON response") from exc


def make_item(
    source: str,
    title: Any,
    url: Any,
    *,
    author: Any = "",
    container: Any = "",
    published: Any = "",
    metrics: list[str] | None = None,
    summary: Any = "",
    tags: list[Any] | None = None,
    hot: float = 0.0,
    discuss_url: Any = "",
) -> dict[str, Any] | None:
    clean_title = _truncate(_clean_text(title), 220)
    clean_url = _safe_url(url)
    if not clean_title or not clean_url:
        return None
    return {
        "source": source,
        "title": clean_title,
        "url": clean_url,
        "discuss_url": _safe_url(discuss_url),
        "author": _truncate(_clean_text(author), 80),
        "container": _truncate(_clean_text(container), 80),
        "published": _iso_date(published),
        "metrics": [m for m in (metrics or []) if m][:5],
        "summary": _truncate(summary, 320),
        "tags": [_truncate(_clean_text(t), 30) for t in (tags or []) if _clean_text(t)][:5],
        "hot": round(_to_float(hot), 3),
    }


def _finalize(source: str, items: list[dict[str, Any] | None], limit: int = 30) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        if not item:
            continue
        key = item["url"].rstrip("/")
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
        if len(out) >= limit:
            break
    return out


# --------------------------------------------------------------------------- #
# Hacker News (Algolia front page, as in lib/hackernews.py)
# --------------------------------------------------------------------------- #


def parse_hackernews(data: Any) -> list[dict[str, Any]]:
    hits = data.get("hits") if isinstance(data, dict) else None
    if not isinstance(hits, list):
        raise SourceError("unexpected Hacker News response shape")
    items: list[dict[str, Any] | None] = []
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        oid = str(hit.get("objectID") or hit.get("story_id") or "")
        title = hit.get("title") or ""
        if not title:
            continue
        points = _to_int(hit.get("points"))
        comments = _to_int(hit.get("num_comments"))
        link = hit.get("url") or (f"https://news.ycombinator.com/item?id={oid}" if oid else "")
        metrics = []
        if points:
            metrics.append(f"{fmt_int(points)} 分")
        metrics.append(f"{fmt_int(comments)} 评论")
        items.append(
            make_item(
                "hackernews",
                title,
                link,
                author=hit.get("author") or "",
                container="Front Page",
                published=hit.get("created_at") or hit.get("created_at_i"),
                metrics=metrics,
                hot=points,
                discuss_url=f"https://news.ycombinator.com/item?id={oid}" if oid else "",
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def fetch_hackernews() -> list[dict[str, Any]]:
    data = http_json(
        "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=35",
        timeout=20,
    )
    return _finalize("hackernews", parse_hackernews(data), limit=30)


# --------------------------------------------------------------------------- #
# GitHub Trending (scrape github.com/trending, fall back to Search API)
# --------------------------------------------------------------------------- #


def parse_github_trending(html_text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any] | None] = []
    for article in re.findall(r"<article[^>]*>.*?</article>", html_text or "", flags=re.S | re.I):
        repo_match = re.search(
            r'<h2[^>]*>.*?<a[^>]*href="/([^/"?#]+)/([^/"?#]+)"',
            article,
            flags=re.S | re.I,
        )
        if not repo_match:
            continue
        owner = repo_match.group(1).strip()
        repo = repo_match.group(2).strip()
        if not owner or not repo:
            continue
        desc_match = re.search(r'<p[^>]*class="[^"]*color-fg-muted[^"]*"[^>]*>(.*?)</p>', article, flags=re.S | re.I)
        if not desc_match:
            desc_match = re.search(r"<p[^>]*>(.*?)</p>", article, flags=re.S | re.I)
        description = _strip_tags(desc_match.group(1)) if desc_match else ""
        lang_match = re.search(r'itemprop="programmingLanguage">([^<]+)<', article)
        language = _clean_text(lang_match.group(1)) if lang_match else ""
        total_stars = 0
        stars_match = re.search(
            r'href="/' + re.escape(owner) + r"/" + re.escape(repo) + r'/stargazers"[^>]*>(.*?)</a>',
            article,
            flags=re.S | re.I,
        )
        if stars_match:
            total_stars = _first_int(_strip_tags(stars_match.group(1)))
        stars_today = 0
        today_match = re.search(r'float-sm-right[^>]*>(.*?)</span>', article, flags=re.S | re.I)
        if today_match:
            stars_today = _first_int(_strip_tags(today_match.group(1)))
        metrics = []
        if stars_today:
            metrics.append(f"{fmt_int(stars_today)} 今日新增")
        if total_stars:
            metrics.append(f"{fmt_int(total_stars)} 总星标")
        items.append(
            make_item(
                "github",
                f"{owner}/{repo}",
                f"https://github.com/{owner}/{repo}",
                container=language or "Trending",
                metrics=metrics,
                summary=description,
                tags=[language] if language else [],
                hot=stars_today or total_stars,
            )
        )
    return [it for it in items if it]


def _parse_github_search(data: Any) -> list[dict[str, Any]]:
    rows = data.get("items") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise SourceError("unexpected GitHub search response shape")
    items: list[dict[str, Any] | None] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        full_name = row.get("full_name") or ""
        url = row.get("html_url") or (f"https://github.com/{full_name}" if full_name else "")
        if not full_name or not url:
            continue
        stars = _to_int(row.get("stargazers_count"))
        forks = _to_int(row.get("forks_count"))
        language = row.get("language") or ""
        metrics = [f"{fmt_int(stars)} 星标"]
        if forks:
            metrics.append(f"{fmt_int(forks)} Fork")
        topics = row.get("topics") if isinstance(row.get("topics"), list) else []
        items.append(
            make_item(
                "github",
                full_name,
                url,
                author=(row.get("owner") or {}).get("login") if isinstance(row.get("owner"), dict) else "",
                container=language or "Repository",
                published=row.get("created_at") or row.get("pushed_at"),
                metrics=metrics,
                summary=row.get("description") or "",
                tags=[language, *topics] if language else topics,
                hot=stars,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def fetch_github() -> list[dict[str, Any]]:
    errors: list[str] = []
    try:
        page = http_get(
            "https://github.com/trending?since=daily",
            timeout=30,
            attempts=1,
            accept="text/html,application/xhtml+xml",
        )
        items = parse_github_trending(page)
        if items:
            return _finalize("github", items, limit=30)
        errors.append("trending page returned no repositories")
    except Exception as exc:
        errors.append(f"trending page: {_error_detail(exc)}")

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    since = (datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%d")
    query = urllib.parse.quote(f"created:>{since}")
    url = f"https://api.github.com/search/repositories?q={query}&sort=stars&order=desc&per_page=25"
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        data = http_json(url, headers=headers, timeout=20)
        items = _parse_github_search(data)
        if items:
            return _finalize("github", items, limit=25)
        errors.append("search API returned no repositories")
    except Exception as exc:
        errors.append(f"search API: {_error_detail(exc)}")
    raise SourceError(" | ".join(errors))


# --------------------------------------------------------------------------- #
# Reddit (shreddit HTML / hot JSON / Atom RSS, same keyless ladder as last30days)
# --------------------------------------------------------------------------- #

_TAG_BODY = r'(?:"[^"]*"|\'[^\']*\'|[^>"\'])*'
_POST_CARD = re.compile(rf"<shreddit-post(?=[\s>]){_TAG_BODY}>", re.IGNORECASE)
_TAG_ATTR = re.compile(
    r'(?<![A-Za-z0-9_.:-])([A-Za-z_:][A-Za-z0-9_.:-]*)'
    r'(?:\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s"\'=<>`]+)))?'
)
_RSS_NS = {"a": "http://www.w3.org/2005/Atom"}


def _xml_fromstring(text: str, label: str) -> ET.Element:
    """Parse a feed defensively: refuse DTD/ENTITY declarations outright."""
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", text or "", flags=re.I):
        raise SourceError(f"{label}: DTD/ENTITY declarations are not allowed")
    try:
        return ET.fromstring(text)
    except ET.ParseError as exc:
        raise SourceError(f"invalid {label} XML") from exc


def _tag_attr(tag: str, name: str) -> str | None:
    wanted = name.lower()
    body = tag.strip()
    if body.endswith(">"):
        body = body[:-1].rstrip()
        if body.endswith("/"):
            body = body[:-1]
    head = re.match(r"^<\s*[^\s>/]+", body)
    if head:
        body = body[head.end():]
    for match in _TAG_ATTR.finditer(body):
        if match.group(1).lower() != wanted:
            continue
        raw = match.group(2) if match.group(2) is not None else (
            match.group(3) if match.group(3) is not None else match.group(4)
        )
        if raw is not None:
            return html.unescape(raw)
    return None


REDDIT_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"
)
REDDIT_HEADERS = {
    "User-Agent": REDDIT_BROWSER_UA,
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.reddit.com/",
}


class _OldRedditParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.things: list[dict[str, Any]] = []
        self._thing: dict[str, Any] | None = None
        self._depth = 0
        self._capture: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "div":
            if self._thing is not None:
                self._depth += 1
            else:
                values = dict(attrs)
                classes = (values.get("class") or "").split()
                if "thing" in classes and "link" in classes and values.get("data-fullname"):
                    self._thing = {"attrs": values}
                    self._depth = 0
            return
        if self._thing is None:
            return
        values = dict(attrs)
        if tag == "a":
            classes = (values.get("class") or "").split()
            if "title" in classes and "title" not in self._thing:
                self._thing["title_href"] = values.get("href") or ""
                self._capture = "title"
                self._buf = []
            elif "comments" in classes and "comments" not in self._thing:
                self._capture = "comments"
                self._buf = []
        elif tag == "time" and not self._thing.get("time_datetime"):
            self._thing["time_datetime"] = values.get("datetime") or ""

    def handle_data(self, data: str) -> None:
        if self._capture is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._capture is not None and self._thing is not None:
            self._thing[self._capture] = _clean_text("".join(self._buf))
            self._capture = None
            self._buf = []
        if tag == "div" and self._thing is not None:
            if self._depth == 0:
                self.things.append(self._thing)
                self._thing = None
            else:
                self._depth -= 1


def parse_reddit_old_html(html_text: str) -> list[dict[str, Any]]:
    parser = _OldRedditParser()
    try:
        parser.feed(html_text or "")
        parser.close()
    except Exception:
        return []
    items: list[dict[str, Any] | None] = []
    for thing in parser.things:
        attrs = thing.get("attrs") or {}
        fullname = str(attrs.get("data-fullname") or "")
        post_id = fullname.removeprefix("t3_")
        title = str(thing.get("title") or "")
        if not post_id or not title:
            continue
        permalink = str(attrs.get("data-permalink") or "")
        if not permalink.startswith("/"):
            title_href = str(thing.get("title_href") or "")
            if title_href.startswith("/"):
                permalink = title_href
            else:
                permalink = f"/r/{attrs.get('data-subreddit') or 'all'}/comments/{post_id}/"
        url = f"https://www.reddit.com{permalink}"
        score = _first_int(str(attrs.get("data-score") or "0"))
        comments = _first_int(str(thing.get("comments") or ""))
        subreddit = str(attrs.get("data-subreddit") or "")
        author = str(attrs.get("data-author") or "")
        published = ""
        raw_timestamp = attrs.get("data-timestamp")
        if raw_timestamp:
            try:
                timestamp = float(str(raw_timestamp))
                if timestamp > 1e11:
                    timestamp /= 1000.0
                published = _iso_date(timestamp)
            except ValueError:
                pass
        if not published and thing.get("time_datetime"):
            published = _iso_date(thing.get("time_datetime"))
        items.append(
            make_item(
                "reddit",
                title,
                url,
                author="" if author in ("[deleted]", "[removed]") else author,
                container=f"r/{subreddit}" if subreddit else "r/all",
                published=published,
                metrics=[f"{fmt_int(score)} 赞", f"{fmt_int(comments)} 评论"],
                hot=score,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def parse_reddit_shreddit(html_text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any] | None] = []
    for match in _POST_CARD.finditer(html_text or ""):
        tag = match.group(0)
        permalink = _tag_attr(tag, "permalink") or ""
        if "/comments/" not in permalink:
            continue
        title = _tag_attr(tag, "post-title") or ""
        score = _first_int(_tag_attr(tag, "score") or "")
        comments = _first_int(_tag_attr(tag, "comment-count") or "")
        subreddit = _tag_attr(tag, "subreddit-name") or ""
        author = _tag_attr(tag, "author") or ""
        created = _tag_attr(tag, "created-timestamp") or ""
        url = permalink if permalink.startswith("http") else f"https://www.reddit.com{permalink}"
        items.append(
            make_item(
                "reddit",
                title,
                url,
                author="" if author in ("[deleted]", "[removed]") else author,
                container=f"r/{subreddit}" if subreddit else "r/all",
                published=created,
                metrics=[f"{fmt_int(score)} 赞", f"{fmt_int(comments)} 评论"],
                hot=score,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def parse_reddit_json(text: str) -> list[dict[str, Any]]:
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError) as exc:
        raise SourceError("invalid Reddit JSON") from exc
    children = ((data.get("data") or {}).get("children")) if isinstance(data, dict) else None
    if not isinstance(children, list):
        raise SourceError("unexpected Reddit JSON shape")
    items: list[dict[str, Any] | None] = []
    for child in children:
        post = child.get("data") if isinstance(child, dict) else None
        if (
            not isinstance(post, dict)
            or post.get("stickied")
            or post.get("promoted")
            or post.get("is_created_from_ads_ui")
        ):
            continue
        permalink = post.get("permalink") or ""
        url = post.get("url") or (f"https://www.reddit.com{permalink}" if permalink else "")
        if permalink.startswith("/"):
            url = f"https://www.reddit.com{permalink}"
        score = _to_int(post.get("score"))
        comments = _to_int(post.get("num_comments"))
        subreddit = post.get("subreddit") or ""
        flair = post.get("link_flair_text") or ""
        items.append(
            make_item(
                "reddit",
                post.get("title") or "",
                url,
                author=post.get("author") or "",
                container=f"r/{subreddit}" if subreddit else "r/all",
                published=post.get("created_utc"),
                metrics=[f"{fmt_int(score)} 赞", f"{fmt_int(comments)} 评论"],
                summary=post.get("selftext") or "",
                tags=[flair] if flair else [],
                hot=score,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def parse_reddit_rss(text: str) -> list[dict[str, Any]]:
    root = _xml_fromstring(text, "Reddit RSS")
    entries = root.findall("a:entry", _RSS_NS)
    if not entries:
        return []
    items: list[dict[str, Any] | None] = []
    for index, entry in enumerate(entries[:40]):
        title = _clean_text(entry.findtext("a:title", default="", namespaces=_RSS_NS))
        link_node = entry.find("a:link", _RSS_NS)
        link = link_node.get("href") if link_node is not None else ""
        author = entry.findtext("a:author/a:name", default="", namespaces=_RSS_NS)
        updated = entry.findtext("a:updated", default="", namespaces=_RSS_NS)
        category = entry.find("a:category", _RSS_NS)
        label = (category.get("label") or category.get("term") or "") if category is not None else ""
        items.append(
            make_item(
                "reddit",
                title,
                link,
                author=author,
                container=label or "r/all",
                published=updated,
                metrics=[],
                hot=float(100 - index),
            )
        )
    return [it for it in items if it]


def _reddit_oauth_token(client_id: str, client_secret: str) -> str:
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("ascii")
    body = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode("ascii")
    request = urllib.request.Request(
        "https://www.reddit.com/api/v1/access_token",
        data=body,
        headers={
            "Authorization": f"Basic {basic}",
            "User-Agent": USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            data = json.loads(response.read(1_000_000).decode("utf-8"))
    except Exception as exc:
        raise SourceError(f"OAuth token: {_error_detail(exc)}") from exc
    token = data.get("access_token") if isinstance(data, dict) else None
    if not token:
        raise SourceError("OAuth token: response has no access_token")
    return str(token)


def fetch_reddit() -> list[dict[str, Any]]:
    errors: list[str] = []
    client_id = (os.environ.get("REDDIT_CLIENT_ID") or "").strip()
    client_secret = (os.environ.get("REDDIT_CLIENT_SECRET") or "").strip()
    if client_id and client_secret:
        try:
            token = _reddit_oauth_token(client_id, client_secret)
            text = http_get(
                "https://oauth.reddit.com/r/all/hot?limit=50&raw_json=1",
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                timeout=15,
                attempts=1,
                accept="application/json",
            )
            items = parse_reddit_json(text)
            if items:
                return _finalize("reddit", items, limit=30)
            errors.append("OAuth: no posts parsed")
        except Exception as exc:
            errors.append(f"OAuth: {_error_detail(exc)}")
    attempts = [
        ("https://www.reddit.com/r/all/hot/", "shreddit", "text/html"),
        ("https://old.reddit.com/r/all/hot/", "old_html", "text/html"),
        ("https://www.reddit.com/r/all/hot.json?limit=50&raw_json=1", "json", "application/json"),
        ("https://old.reddit.com/r/all/hot.json?limit=50&raw_json=1", "json", "application/json"),
        ("https://www.reddit.com/r/all/hot/.rss", "rss", "application/atom+xml"),
        ("https://old.reddit.com/r/all/hot/.rss", "rss", "application/atom+xml"),
    ]
    for url, kind, accept in attempts:
        try:
            headers = {**REDDIT_HEADERS, "Accept": accept}
            text = http_get(url, headers=headers, timeout=8, attempts=1, accept=accept)
            if kind == "shreddit":
                items = parse_reddit_shreddit(text)
            elif kind == "old_html":
                items = parse_reddit_old_html(text)
            elif kind == "json":
                items = parse_reddit_json(text)
            else:
                items = parse_reddit_rss(text)
            if items:
                return _finalize("reddit", items, limit=30)
            errors.append(f"{_host_path(url)}: no posts parsed")
        except Exception as exc:
            errors.append(f"{_host_path(url)}: {_error_detail(exc)}")
    raise SourceError(" | ".join(errors))


# --------------------------------------------------------------------------- #
# V2EX (public hot topics API)
# --------------------------------------------------------------------------- #


def parse_v2ex(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, list):
        raise SourceError("unexpected V2EX response shape")
    items: list[dict[str, Any] | None] = []
    for topic in data:
        if not isinstance(topic, dict):
            continue
        tid = topic.get("id")
        title = topic.get("title") or ""
        url = topic.get("url") or (f"https://www.v2ex.com/t/{tid}" if tid else "")
        node = topic.get("node") if isinstance(topic.get("node"), dict) else {}
        member = topic.get("member") if isinstance(topic.get("member"), dict) else {}
        node_title = node.get("title") or node.get("name") or ""
        replies = _to_int(topic.get("replies"))
        summary = _strip_tags(topic.get("content_rendered") or topic.get("content") or "")
        items.append(
            make_item(
                "v2ex",
                title,
                url,
                author=member.get("username") or "",
                container=node_title or "V2EX",
                published=topic.get("created"),
                metrics=[f"{fmt_int(replies)} 回复"],
                summary=summary,
                tags=[node_title] if node_title else [],
                hot=replies,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def fetch_v2ex() -> list[dict[str, Any]]:
    data = http_json("https://www.v2ex.com/api/topics/hot.json", timeout=12, attempts=1)
    return _finalize("v2ex", parse_v2ex(data), limit=30)


# --------------------------------------------------------------------------- #
# Juejin (web client article_rank hot endpoint, as in lib/juejin.py)
# --------------------------------------------------------------------------- #


def parse_juejin(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, dict) or data.get("err_no") not in (0, None):
        detail = data.get("err_msg") if isinstance(data, dict) else type(data).__name__
        raise SourceError(f"unexpected Juejin response: {detail}")
    rows = data.get("data")
    if not isinstance(rows, list):
        raise SourceError("unexpected Juejin data shape")
    items: list[dict[str, Any] | None] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        content = row.get("content") if isinstance(row.get("content"), dict) else {}
        counter = row.get("content_counter") if isinstance(row.get("content_counter"), dict) else {}
        author = row.get("author") if isinstance(row.get("author"), dict) else {}
        cid = content.get("content_id") or ""
        title = content.get("title") or ""
        if not cid or not title:
            continue
        metrics = []
        if counter.get("hot_rank") is not None:
            metrics.append(f"热度 {fmt_int(counter.get('hot_rank'))}")
        if counter.get("view") is not None:
            metrics.append(f"浏览 {fmt_int(counter.get('view'))}")
        if counter.get("like") is not None:
            metrics.append(f"点赞 {fmt_int(counter.get('like'))}")
        if counter.get("comment_count") is not None:
            metrics.append(f"评论 {fmt_int(counter.get('comment_count'))}")
        items.append(
            make_item(
                "juejin",
                title,
                f"https://juejin.cn/post/{cid}",
                author=author.get("name") or "",
                container="掘金热榜",
                metrics=metrics,
                summary=content.get("brief") or "",
                hot=_to_float(counter.get("hot_rank")),
            )
        )
    return [it for it in items if it]


def fetch_juejin() -> list[dict[str, Any]]:
    data = http_json(
        "https://api.juejin.cn/content_api/v1/content/article_rank"
        "?category_id=1&type=hot&aid=2608&spider=0",
        timeout=15,
    )
    return _finalize("juejin", parse_juejin(data), limit=30)


# --------------------------------------------------------------------------- #
# DEV Community (Forem public API)
# --------------------------------------------------------------------------- #


def parse_devto(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, list):
        raise SourceError("unexpected dev.to response shape")
    items: list[dict[str, Any] | None] = []
    for row in data:
        if not isinstance(row, dict):
            continue
        user = row.get("user") if isinstance(row.get("user"), dict) else {}
        reactions = _to_int(row.get("public_reactions_count") or row.get("positive_reactions_count"))
        comments = _to_int(row.get("comments_count"))
        tag_list = row.get("tag_list") or []
        if isinstance(tag_list, str):
            tag_list = [t.strip() for t in tag_list.split(",") if t.strip()]
        metrics = [f"{fmt_int(reactions)} 赞", f"{fmt_int(comments)} 评论"]
        reading = _to_int(row.get("reading_time_minutes"))
        if reading:
            metrics.append(f"{reading} 分钟阅读")
        items.append(
            make_item(
                "devto",
                row.get("title") or "",
                row.get("url") or row.get("canonical_url") or "",
                author=user.get("name") or user.get("username") or "",
                container="DEV",
                published=row.get("published_at") or row.get("published_timestamp"),
                metrics=metrics,
                summary=row.get("description") or "",
                tags=list(tag_list),
                hot=reactions,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def fetch_devto() -> list[dict[str, Any]]:
    data = http_json("https://dev.to/api/articles?top=1&per_page=30", timeout=15)
    items = parse_devto(data)
    if len(items) < 5:
        data = http_json("https://dev.to/api/articles?top=7&per_page=30", timeout=15)
        items = parse_devto(data)
    return _finalize("devto", items, limit=30)


# --------------------------------------------------------------------------- #
# Techmeme (RSS feed; same publication as techmeme-pp-cli in last30days)
# --------------------------------------------------------------------------- #


def parse_techmeme(xml_text: str) -> list[dict[str, Any]]:
    root = _xml_fromstring(xml_text, "Techmeme RSS")
    channel = root.find("channel")
    if channel is None:
        channel = root
    items: list[dict[str, Any] | None] = []
    for index, node in enumerate(channel.findall("item")[:25]):
        raw_title = _clean_text(node.findtext("title") or "")
        if not raw_title:
            continue
        link = _safe_url(node.findtext("link") or "")
        description_html = node.findtext("description") or ""
        external = ""
        href_match = re.search(r'<a\s+href="([^"]+)"', description_html, flags=re.I)
        if href_match:
            external = _safe_url(href_match.group(1))
        title = raw_title
        author = ""
        paren_match = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", raw_title)
        if paren_match:
            title = paren_match.group(1).strip()
            author = paren_match.group(2).strip()
        summary = _strip_tags(description_html)
        items.append(
            make_item(
                "techmeme",
                title,
                external or link,
                author=author,
                container="",
                published=node.findtext("pubDate") or "",
                metrics=[],
                summary=summary,
                hot=float(100 - index),
                discuss_url=link if external and link and link != external else "",
            )
        )
    return [it for it in items if it]


def fetch_techmeme() -> list[dict[str, Any]]:
    text = http_get("https://www.techmeme.com/feed.xml", timeout=20)
    return _finalize("techmeme", parse_techmeme(text), limit=25)


# --------------------------------------------------------------------------- #
# Google News (RSS; the topic-less news_rss lane)
# --------------------------------------------------------------------------- #


def _parse_rss_generic(xml_text: str, source: str, container: str, limit: int = 25) -> list[dict[str, Any]]:
    root = _xml_fromstring(xml_text, f"{source} RSS")
    channel = root.find("channel")
    if channel is None:
        channel = root
    items: list[dict[str, Any] | None] = []
    for index, node in enumerate(channel.findall("item")[:limit]):
        title = _clean_text(node.findtext("title") or "")
        link = _safe_url(node.findtext("link") or "")
        if not title or not link:
            continue
        publisher = _clean_text(node.findtext("source") or "")
        published = _iso_date(node.findtext("pubDate") or "")
        summary = _strip_tags(node.findtext("description") or "")
        items.append(
            make_item(
                source,
                title,
                link,
                author=publisher,
                container=container,
                published=published,
                metrics=[],
                summary=summary,
                hot=float(500 - index),
            )
        )
    return [it for it in items if it]


def fetch_google_news() -> list[dict[str, Any]]:
    feeds = [
        ("https://news.google.com/rss?hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "Google News 中文"),
        ("https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en", "Google News"),
    ]
    errors: list[str] = []
    for url, label in feeds:
        try:
            text = http_get(url, timeout=10, attempts=1, accept="application/rss+xml,application/xml")
            items = _parse_rss_generic(text, "news_rss", label, limit=25)
            if items:
                return _finalize("news_rss", items, limit=25)
            errors.append(f"{label}: empty feed")
        except Exception as exc:
            errors.append(f"{label}: {_error_detail(exc)}")
    raise SourceError(" | ".join(errors))


# --------------------------------------------------------------------------- #
# arXiv (Atom API, cs.AI / cs.CL / cs.LG / cs.CV latest)
# --------------------------------------------------------------------------- #

_ARXIV_NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def parse_arxiv(xml_text: str) -> list[dict[str, Any]]:
    root = _xml_fromstring(xml_text, "arXiv Atom response")
    items: list[dict[str, Any] | None] = []
    for index, entry in enumerate(root.findall("a:entry", _ARXIV_NS)[:25]):
        title = _clean_text(entry.findtext("a:title", default="", namespaces=_ARXIV_NS))
        if not title or title.lower().startswith("error"):
            continue
        raw_id = entry.findtext("a:id", default="", namespaces=_ARXIV_NS)
        link = raw_id.replace("http://", "https://", 1) if raw_id.startswith("http://") else raw_id
        link_node = entry.find("a:link", _ARXIV_NS)
        if link_node is not None and link_node.get("href"):
            candidate = link_node.get("href") or ""
            if candidate.startswith("http://"):
                candidate = candidate.replace("http://", "https://", 1)
            link = candidate or link
        authors = [
            _clean_text(author.findtext("a:name", default="", namespaces=_ARXIV_NS))
            for author in entry.findall("a:author", _ARXIV_NS)
        ]
        authors = [a for a in authors if a]
        author_text = ", ".join(authors[:3]) + (" 等" if len(authors) > 3 else "")
        primary = entry.find("arxiv:primary_category", _ARXIV_NS)
        primary_term = primary.get("term") if primary is not None else ""
        categories = [c.get("term") for c in entry.findall("a:category", _ARXIV_NS) if c.get("term")]
        summary = _clean_text(entry.findtext("a:summary", default="", namespaces=_ARXIV_NS))
        items.append(
            make_item(
                "arxiv",
                title,
                link,
                author=author_text,
                container=primary_term or "arXiv",
                published=entry.findtext("a:published", default="", namespaces=_ARXIV_NS),
                metrics=[f"{len(authors)} 位作者"] if authors else [],
                summary=summary,
                tags=categories,
                hot=float(100 - index),
            )
        )
    return [it for it in items if it]


def fetch_arxiv() -> list[dict[str, Any]]:
    query = {"search_query": "cat:cs.AI OR cat:cs.CL OR cat:cs.LG OR cat:cs.CV"}
    params = {
        **query,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": "25",
    }
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(params)
    text = http_get(url, timeout=25, attempts=2, accept="application/atom+xml")
    return _finalize("arxiv", parse_arxiv(text), limit=25)


# --------------------------------------------------------------------------- #
# Polymarket (gamma-api events by 24h volume, as in lib/polymarket.py)
# --------------------------------------------------------------------------- #


def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except (json.JSONDecodeError, ValueError):
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def _market_outcomes(market: dict[str, Any]) -> str:
    outcomes = _json_list(market.get("outcomes"))
    prices = _json_list(market.get("outcomePrices"))
    parts: list[str] = []
    for name, price in zip(outcomes[:3], prices[:3]):
        try:
            pct = float(price) * 100
        except (TypeError, ValueError):
            continue
        label = _clean_text(name)
        if label:
            parts.append(f"{label} {pct:.0f}%")
    return " · ".join(parts)


def parse_polymarket_events(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, dict):
        events = data.get("events") if isinstance(data.get("events"), list) else data.get("data")
    else:
        events = data
    if not isinstance(events, list):
        raise SourceError("unexpected Polymarket events shape")
    items: list[dict[str, Any] | None] = []
    for event in events:
        if not isinstance(event, dict):
            continue
        title = event.get("title") or event.get("question") or ""
        slug = event.get("slug") or ""
        if not title or not slug:
            continue
        volume_24h = _to_float(event.get("volume24hr") or event.get("volume24hrClob"))
        volume = _to_float(event.get("volume") or event.get("volumeNum"))
        end_date = str(event.get("endDate") or "")[:10]
        markets = event.get("markets") if isinstance(event.get("markets"), list) else []
        outcome_parts: list[str] = []
        for market in markets[:3]:
            if not isinstance(market, dict):
                continue
            odds = _market_outcomes(market)
            if not odds:
                continue
            label = _clean_text(market.get("groupItemTitle") or "")
            outcome_parts.append(f"{label}：{odds}" if label and len(markets) > 1 else odds)
        metrics = []
        if volume_24h:
            metrics.append(f"24h 交易量 {fmt_money(volume_24h)}")
        elif volume:
            metrics.append(f"交易量 {fmt_money(volume)}")
        if end_date:
            metrics.append(f"截止 {end_date}")
        tags = [
            _clean_text(t.get("label") or t.get("name") or "")
            for t in (event.get("tags") if isinstance(event.get("tags"), list) else [])
            if isinstance(t, dict)
        ]
        summary = " / ".join(outcome_parts[:2]) or _strip_tags(event.get("description") or "")
        items.append(
            make_item(
                "polymarket",
                title,
                f"https://polymarket.com/event/{slug}",
                container="热门事件",
                metrics=metrics,
                summary=summary,
                tags=tags,
                hot=volume_24h or volume,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def parse_polymarket_markets(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, dict):
        rows = data.get("markets") if isinstance(data.get("markets"), list) else data.get("data")
    else:
        rows = data
    if not isinstance(rows, list):
        raise SourceError("unexpected Polymarket markets shape")
    items: list[dict[str, Any] | None] = []
    for market in rows:
        if not isinstance(market, dict):
            continue
        question = market.get("question") or market.get("title") or ""
        slug = market.get("slug") or ""
        if not question or not slug:
            continue
        volume_24h = _to_float(market.get("volume24hr") or market.get("volume24hrClob"))
        volume = _to_float(market.get("volumeNum") or market.get("volume"))
        odds = _market_outcomes(market)
        end_date = str(market.get("endDate") or "")[:10]
        metrics = []
        if volume_24h:
            metrics.append(f"24h 交易量 {fmt_money(volume_24h)}")
        elif volume:
            metrics.append(f"交易量 {fmt_money(volume)}")
        if end_date:
            metrics.append(f"截止 {end_date}")
        items.append(
            make_item(
                "polymarket",
                question,
                f"https://polymarket.com/market/{slug}",
                container="热门市场",
                metrics=metrics,
                summary=odds,
                hot=volume_24h or volume,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def fetch_polymarket() -> list[dict[str, Any]]:
    errors: list[str] = []
    try:
        data = http_json(
            "https://gamma-api.polymarket.com/events?"
            "active=true&closed=false&order=volume24hr&ascending=false&limit=20",
            timeout=12,
            attempts=1,
        )
        items = parse_polymarket_events(data)
        if items:
            return _finalize("polymarket", items, limit=20)
        errors.append("events: empty")
    except Exception as exc:
        errors.append(f"events: {_error_detail(exc)}")
    try:
        data = http_json(
            "https://gamma-api.polymarket.com/markets?"
            "active=true&closed=false&order=volume24hr&ascending=false&limit=25",
            timeout=12,
            attempts=1,
        )
        items = parse_polymarket_markets(data)
        if items:
            return _finalize("polymarket", items, limit=25)
        errors.append("markets: empty")
    except Exception as exc:
        errors.append(f"markets: {_error_detail(exc)}")
    raise SourceError(" | ".join(errors))


# --------------------------------------------------------------------------- #
# Bluesky (public AppView "What's Hot" feed, trending-topics fallback)
# --------------------------------------------------------------------------- #

_BSKY_WHATS_HOT = "at://did:plc:z72i7hdynmk6r22z27h6tvur/app.bsky.feed.generator/whats-hot"


def parse_bluesky_feed(data: Any) -> list[dict[str, Any]]:
    feed = data.get("feed") if isinstance(data, dict) else None
    if not isinstance(feed, list):
        raise SourceError("unexpected Bluesky feed shape")
    items: list[dict[str, Any] | None] = []
    for entry in feed:
        post = entry.get("post") if isinstance(entry, dict) else None
        if not isinstance(post, dict):
            continue
        author = post.get("author") if isinstance(post.get("author"), dict) else {}
        record = post.get("record") if isinstance(post.get("record"), dict) else {}
        handle = author.get("handle") or ""
        uri = post.get("uri") or ""
        rkey = uri.rsplit("/", 1)[-1] if uri else ""
        text = _clean_text(record.get("text") or "")
        if not text or not handle or not rkey:
            continue
        likes = _to_int(post.get("likeCount"))
        reposts = _to_int(post.get("repostCount"))
        replies = _to_int(post.get("replyCount"))
        title = _truncate(text, 110)
        summary = text if len(text) > 110 else ""
        metrics = [f"{fmt_int(likes)} 赞", f"{fmt_int(reposts)} 转发", f"{fmt_int(replies)} 回复"]
        items.append(
            make_item(
                "bluesky",
                title,
                f"https://bsky.app/profile/{handle}/post/{rkey}",
                author=handle,
                container="What's Hot",
                published=post.get("indexedAt") or record.get("createdAt"),
                metrics=metrics,
                summary=summary,
                hot=likes + 2 * reposts + 1.5 * replies,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def parse_bluesky_trending(data: Any) -> list[dict[str, Any]]:
    topics = data.get("topics") if isinstance(data, dict) else None
    if not isinstance(topics, list):
        raise SourceError("unexpected Bluesky trending shape")
    items: list[dict[str, Any] | None] = []
    for index, topic in enumerate(topics[:20]):
        if not isinstance(topic, dict):
            continue
        name = _clean_text(topic.get("topic") or topic.get("name") or "")
        if not name:
            continue
        link = _safe_url(topic.get("link") or "")
        url = link or "https://bsky.app/search?q=" + urllib.parse.quote(name)
        items.append(
            make_item(
                "bluesky",
                f"#{name}" if not name.startswith("#") else name,
                url,
                container="Trending",
                hot=float(100 - index),
            )
        )
    return [it for it in items if it]


def fetch_bluesky() -> list[dict[str, Any]]:
    errors: list[str] = []
    try:
        feed_url = (
            "https://public.api.bsky.app/xrpc/app.bsky.feed.getFeed?"
            + urllib.parse.urlencode({"feed": _BSKY_WHATS_HOT, "limit": "30"})
        )
        data = http_json(feed_url, timeout=12, attempts=1)
        items = parse_bluesky_feed(data)
        if items:
            return _finalize("bluesky", items, limit=30)
        errors.append("whats-hot feed: empty")
    except Exception as exc:
        errors.append(f"whats-hot feed: {_error_detail(exc)}")
    try:
        data = http_json(
            "https://public.api.bsky.app/xrpc/app.bsky.unspecced.getTrendingTopics?limit=20",
            timeout=12,
            attempts=1,
        )
        items = parse_bluesky_trending(data)
        if items:
            return _finalize("bluesky", items, limit=20)
        errors.append("trending topics: empty")
    except Exception as exc:
        errors.append(f"trending topics: {_error_detail(exc)}")
    raise SourceError(" | ".join(errors))


# --------------------------------------------------------------------------- #
# Telegram (public channel web preview, keyless; adapted from Horizon)
# --------------------------------------------------------------------------- #

TELEGRAM_BASES = ("https://telegram.me/s", "https://telegram.dog/s", "https://t.me/s")


class _TelegramParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.messages: list[dict[str, Any]] = []
        self._msg: dict[str, Any] | None = None
        self._depth = 0
        self._text_depth: int | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "div":
            values = dict(attrs)
            classes = (values.get("class") or "").split()
            if self._msg is None:
                if "tgme_widget_message" in classes and values.get("data-post"):
                    self._msg = {
                        "data_post": values.get("data-post") or "",
                        "text": "",
                        "links": [],
                        "datetime": "",
                    }
                    self._depth = 0
                    self._text_depth = None
                return
            self._depth += 1
            if "tgme_widget_message_text" in classes:
                self._text_depth = self._depth
                self._buf = []
            return
        if self._msg is None:
            return
        values = dict(attrs)
        if tag == "time" and not self._msg.get("datetime"):
            self._msg["datetime"] = values.get("datetime") or ""
        if self._text_depth is not None:
            if tag == "br":
                self._buf.append("\n")
            elif tag == "a":
                href = values.get("href") or ""
                if href:
                    self._msg["links"].append(href)

    def handle_data(self, data: str) -> None:
        if self._msg is not None and self._text_depth is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "div" or self._msg is None:
            return
        if self._text_depth is not None and self._depth == self._text_depth:
            self._msg["text"] = "".join(self._buf).strip()
            self._text_depth = None
        if self._depth == 0:
            if self._msg.get("text"):
                self.messages.append(self._msg)
            self._msg = None
            self._text_depth = None
        else:
            self._depth -= 1


def _telegram_title(text: str) -> str:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    first = lines[0] if lines else ""
    if len(first) <= 80:
        return first
    match = re.search(r"[。！？.!?]", first[:80])
    if match:
        return first[: match.end()]
    return first[:80].rstrip()


def parse_telegram(html_text: str, channel: str = "") -> list[dict[str, Any]]:
    parser = _TelegramParser()
    try:
        parser.feed(html_text or "")
        parser.close()
    except Exception:
        return []
    items: list[dict[str, Any] | None] = []
    for index, message in enumerate(parser.messages):
        data_post = str(message.get("data_post") or "")
        msg_id = data_post.rsplit("/", 1)[-1] if data_post else ""
        text = str(message.get("text") or "").strip()
        if not data_post or not msg_id or not text:
            continue
        msg_channel = data_post.split("/", 1)[0] if "/" in data_post else channel
        msg_url = f"https://t.me/{data_post}"
        external = ""
        for href in message.get("links") or []:
            candidate = _safe_url(href)
            if not candidate:
                continue
            try:
                host = urllib.parse.urlsplit(candidate).hostname or ""
            except ValueError:
                continue
            if host.lower() not in {"t.me", "telegram.me", "telegram.dog", "www.telegram.me"}:
                external = candidate
                break
        title = _telegram_title(text)
        if not title:
            continue
        items.append(
            make_item(
                "telegram",
                title,
                external or msg_url,
                author=f"@{msg_channel}",
                container=f"@{msg_channel}",
                published=message.get("datetime") or "",
                summary=text,
                hot=float(100 - index),
                discuss_url=msg_url if external and external != msg_url else "",
            )
        )
    return [it for it in items if it]


def fetch_telegram() -> list[dict[str, Any]]:
    raw_channels = os.environ.get("TELEGRAM_CHANNELS") or "zaihuapd"
    channels: list[str] = []
    for part in raw_channels.split(","):
        name = part.strip().lstrip("@")
        if re.fullmatch(r"[A-Za-z0-9_]{3,64}", name) and name not in channels:
            channels.append(name)
    if not channels:
        raise SourceError("TELEGRAM_CHANNELS 中没有合法的公开频道名")
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    headers = {"User-Agent": REDDIT_BROWSER_UA, "Accept": "text/html,application/xhtml+xml"}
    for channel in channels[:5]:
        last_error: Exception | None = None
        for base in TELEGRAM_BASES:
            url = f"{base}/{channel}"
            try:
                text = http_get(url, headers=headers, timeout=20, attempts=1, accept="text/html")
                if "tgme_page" in text and "tgme_widget_message" not in text:
                    raise SourceError("频道没有公开网页预览")
                parsed = parse_telegram(text, channel)
                if parsed:
                    items.extend(parsed)
                    last_error = None
                    break
                last_error = SourceError("页面中没有解析到消息")
            except Exception as exc:
                last_error = exc
        if last_error is not None:
            errors.append(f"@{channel}: {_error_detail(last_error)}")
    if not items:
        raise SourceError(" | ".join(errors) or "Telegram 没有解析到消息")
    items.sort(key=lambda it: it.get("published") or "", reverse=True)
    for index, item in enumerate(items):
        item["hot"] = float(100 - index)
    return _finalize("telegram", items, limit=30)


# --------------------------------------------------------------------------- #
# StockTwits (trending symbols)
# --------------------------------------------------------------------------- #


def parse_stocktwits(data: Any) -> list[dict[str, Any]]:
    rows = None
    if isinstance(data, dict):
        for key in ("symbols", "data", "trending"):
            if isinstance(data.get(key), list):
                rows = data[key]
                break
    if not isinstance(rows, list):
        raise SourceError("unexpected StockTwits response shape")
    items: list[dict[str, Any] | None] = []
    for index, row in enumerate(rows[:25]):
        if not isinstance(row, dict):
            continue
        symbol = _clean_text(row.get("symbol") or "")
        if not symbol:
            continue
        name = _clean_text(row.get("title") or row.get("name") or "")
        watch = _to_int(row.get("watchlist_count") or row.get("watchlistCount"))
        metrics = []
        if watch:
            metrics.append(f"{fmt_int(watch)} 关注")
        items.append(
            make_item(
                "stocktwits",
                f"${symbol} {name}".strip(),
                f"https://stocktwits.com/symbol/{urllib.parse.quote(symbol)}",
                container="热门标的",
                metrics=metrics,
                hot=float(watch) if watch else float(100 - index),
            )
        )
    return [it for it in items if it]


def fetch_stocktwits() -> list[dict[str, Any]]:
    token = (os.environ.get("STOCKTWITS_ACCESS_TOKEN") or "").strip()
    if not token:
        raise SourceSkipped("StockTwits API 现在需要访问令牌（配置 STOCKTWITS_ACCESS_TOKEN）")
    data = http_json(
        "https://api.stocktwits.com/api/2/trending/symbols.json",
        headers={"Accept": "application/json", "Authorization": f"Bearer {token}"},
        timeout=15,
        attempts=1,
    )
    return _finalize("stocktwits", parse_stocktwits(data), limit=25)


# --------------------------------------------------------------------------- #
# Digg (digg-pp-cli top, same CLI gate as last30days)
# --------------------------------------------------------------------------- #


def _json_from_stdout(stdout: str) -> Any:
    text = (stdout or "").strip()
    if not text:
        raise SourceError("empty CLI output")
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except (json.JSONDecodeError, ValueError):
            pass
    raise SourceError("CLI did not return valid JSON")


def parse_digg(data: Any) -> list[dict[str, Any]]:
    rows = data.get("results") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise SourceError("unexpected Digg response shape")
    items: list[dict[str, Any] | None] = []
    for index, row in enumerate(rows[:25]):
        if not isinstance(row, dict):
            continue
        title = row.get("title") or ""
        url = row.get("url") or ""
        if not title or not url:
            continue
        score = row.get("diggScore")
        score_value = _to_float(score) if isinstance(score, (int, float)) and not isinstance(score, bool) else None
        post_count = _to_int(row.get("postCount") or row.get("sourceCount"))
        authors = _to_int(row.get("uniqueAuthors"))
        metrics = []
        if score_value is not None:
            metrics.append(f"Digg Score {score_value:g}")
        if post_count:
            metrics.append(f"{fmt_int(post_count)} 帖子")
        if authors:
            metrics.append(f"{fmt_int(authors)} 作者")
        topic = _clean_text(row.get("topic") or "")
        items.append(
            make_item(
                "digg",
                title,
                url,
                container=topic or "Digg Top",
                published=row.get("publishedAt"),
                metrics=metrics,
                summary=row.get("tldr") or "",
                tags=[topic] if topic else [],
                hot=score_value if score_value is not None else float(100 - index),
            )
        )
    return [it for it in items if it]


def fetch_digg() -> list[dict[str, Any]]:
    binary = shutil.which("digg-pp-cli")
    if not binary:
        raise SourceSkipped(
            "未找到 digg-pp-cli（安装：npx -y @mvanhorn/printing-press-library install digg --cli-only）"
        )
    try:
        proc = subprocess.run(
            [binary, "top", "--agent", "--limit", "25"],
            capture_output=True,
            text=True,
            timeout=50,
        )
    except subprocess.TimeoutExpired as exc:
        raise SourceError("digg-pp-cli timed out") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        message = detail[-1][:200] if detail else f"exit {proc.returncode}"
        raise SourceError(f"digg-pp-cli: {message}")
    data = _json_from_stdout(proc.stdout)
    return _finalize("digg", parse_digg(data), limit=25)


# --------------------------------------------------------------------------- #
# YouTube (Data API mostPopular; requires a free API key)
# --------------------------------------------------------------------------- #


def parse_youtube_api(data: Any) -> list[dict[str, Any]]:
    rows = data.get("items") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        detail = None
        if isinstance(data, dict) and isinstance(data.get("error"), dict):
            detail = data["error"].get("message")
        raise SourceError(f"unexpected YouTube response{': ' + str(detail) if detail else ''}")
    items: list[dict[str, Any] | None] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        snippet = row.get("snippet") if isinstance(row.get("snippet"), dict) else {}
        stats = row.get("statistics") if isinstance(row.get("statistics"), dict) else {}
        video_id = row.get("id") or ""
        title = snippet.get("title") or ""
        if not video_id or not title:
            continue
        views = _to_int(stats.get("viewCount"))
        likes = _to_int(stats.get("likeCount"))
        comments = _to_int(stats.get("commentCount"))
        metrics = [f"{fmt_int(views)} 播放"]
        if likes:
            metrics.append(f"{fmt_int(likes)} 点赞")
        if comments:
            metrics.append(f"{fmt_int(comments)} 评论")
        items.append(
            make_item(
                "youtube",
                title,
                f"https://www.youtube.com/watch?v={video_id}",
                author=snippet.get("channelTitle") or "",
                container="最热视频",
                published=snippet.get("publishedAt") or "",
                metrics=metrics,
                summary=snippet.get("description") or "",
                tags=snippet.get("tags") if isinstance(snippet.get("tags"), list) else [],
                hot=views,
            )
        )
    cleaned = [it for it in items if it]
    cleaned.sort(key=lambda it: -it["hot"])
    return cleaned


def fetch_youtube() -> list[dict[str, Any]]:
    api_key = (os.environ.get("YOUTUBE_API_KEY") or "").strip()
    if not api_key:
        raise SourceSkipped(
            "未配置 YOUTUBE_API_KEY（YouTube 公开 trending 页已下线，请使用免费的 YouTube Data API Key）"
        )
    region = (os.environ.get("YOUTUBE_REGION") or "US").strip().upper()[:2] or "US"
    params = {
        "part": "snippet,statistics",
        "chart": "mostPopular",
        "regionCode": region,
        "maxResults": "25",
        "key": api_key,
    }
    data = http_json(
        "https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode(params),
        timeout=20,
    )
    return _finalize("youtube", parse_youtube_api(data), limit=25)


# --------------------------------------------------------------------------- #
# X (trending topics via X API bearer token; optional credential)
# --------------------------------------------------------------------------- #


def parse_x_trends(rows: list[Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any] | None] = []
    for index, row in enumerate(rows[:25]):
        if not isinstance(row, dict):
            continue
        name = _clean_text(row.get("trend_name") or row.get("name") or "")
        if not name:
            continue
        count = _to_int(row.get("tweet_count") or row.get("tweet_volume"))
        link = _safe_url(row.get("url") or "") or (
            "https://x.com/search?q=" + urllib.parse.quote(name)
        )
        metrics = [f"{fmt_int(count)} 推文"] if count else []
        items.append(
            make_item(
                "x",
                name,
                link,
                container="趋势",
                metrics=metrics,
                hot=float(count) if count else float(100 - index),
            )
        )
    return [it for it in items if it]


def _x_trend_rows(data: Any) -> list[Any]:
    if isinstance(data, dict) and isinstance(data.get("data"), list):
        return data["data"]
    if isinstance(data, list):
        if data and isinstance(data[0], dict) and isinstance(data[0].get("trends"), list):
            return data[0]["trends"]
        return data
    return []


def fetch_x() -> list[dict[str, Any]]:
    token = (os.environ.get("X_BEARER_TOKEN") or "").strip()
    if not token:
        raise SourceSkipped("未配置 X_BEARER_TOKEN（X 趋势接口需要访问令牌）")
    woeid = (os.environ.get("X_WOEID") or "1").strip() or "1"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    errors: list[str] = []
    endpoints = [
        f"https://api.x.com/2/trends/by/woeid/{urllib.parse.quote(woeid)}?max_trends=25",
        f"https://api.twitter.com/2/trends/by/woeid/{urllib.parse.quote(woeid)}?max_trends=25",
        f"https://api.x.com/1.1/trends/place.json?id={urllib.parse.quote(woeid)}",
        f"https://api.twitter.com/1.1/trends/place.json?id={urllib.parse.quote(woeid)}",
    ]
    for url in endpoints:
        try:
            data = http_json(url, headers=headers, timeout=15, attempts=1)
            rows = _x_trend_rows(data)
            items = parse_x_trends(rows)
            if items:
                return _finalize("x", items, limit=25)
            errors.append(f"{_host_path(url)}: empty trends")
        except Exception as exc:
            errors.append(f"{_host_path(url)}: {_error_detail(exc)}")
    raise SourceError(" | ".join(errors))


# --------------------------------------------------------------------------- #
# Source registry
# --------------------------------------------------------------------------- #

FETCHERS: list[dict[str, Any]] = [
    {
        "id": "hackernews",
        "name": "Hacker News",
        "kind": "科技社区",
        "home": "https://news.ycombinator.com/",
        "method": "Algolia API · Front Page",
        "hint": "Keyless；若失败可检查网络或稍后重试",
        "fetch": fetch_hackernews,
    },
    {
        "id": "reddit",
        "name": "Reddit",
        "kind": "综合社区",
        "home": "https://www.reddit.com/r/all/hot/",
        "method": "r/all 热榜（shreddit / old.reddit / JSON / RSS 多级回退）",
        "hint": "Reddit 常拦截数据中心 IP；建议配置 OAuth Secrets，Actions 中若失败可查看错误详情",
        "fetch": fetch_reddit,
    },
    {
        "id": "github",
        "name": "GitHub Trending",
        "kind": "开源趋势",
        "home": "https://github.com/trending",
        "method": "Trending 页面 + Search API 回退",
        "hint": "Keyless；Actions 自带 GITHUB_TOKEN 提升回退接口配额",
        "fetch": fetch_github,
    },
    {
        "id": "v2ex",
        "name": "V2EX",
        "kind": "中文技术社区",
        "home": "https://www.v2ex.com/",
        "method": "V2EX API v1 · 热门主题",
        "hint": "Keyless；若超时可能是区域网络限制",
        "fetch": fetch_v2ex,
    },
    {
        "id": "juejin",
        "name": "掘金",
        "kind": "中文技术社区",
        "home": "https://juejin.cn/",
        "method": "content_api 热榜榜单",
        "hint": "Keyless；接口来自掘金 Web 客户端",
        "fetch": fetch_juejin,
    },
    {
        "id": "devto",
        "name": "DEV Community",
        "kind": "开发者社区",
        "home": "https://dev.to/",
        "method": "Forem API · top=1（不足时 top=7）",
        "hint": "Keyless",
        "fetch": fetch_devto,
    },
    {
        "id": "techmeme",
        "name": "Techmeme",
        "kind": "科技新闻",
        "home": "https://www.techmeme.com/",
        "method": "Techmeme RSS（techmeme-pp-cli 同源）",
        "hint": "Keyless",
        "fetch": fetch_techmeme,
    },
    {
        "id": "news_rss",
        "name": "Google News",
        "kind": "综合新闻",
        "home": "https://news.google.com/",
        "method": "Google News RSS（中文，失败回退英文）",
        "hint": "Keyless；本地网络常不可达，Actions 可抓取",
        "fetch": fetch_google_news,
    },
    {
        "id": "arxiv",
        "name": "arXiv",
        "kind": "AI 论文",
        "home": "https://arxiv.org/",
        "method": "arXiv Atom API · cs.AI/CL/LG/CV 最新",
        "hint": "Keyless；arXiv API 偶发限流，已自动重试",
        "fetch": fetch_arxiv,
    },
    {
        "id": "polymarket",
        "name": "Polymarket",
        "kind": "预测市场",
        "home": "https://polymarket.com/",
        "method": "Gamma API · 24h 交易量",
        "hint": "Keyless；本地网络常不可达，Actions 可抓取",
        "fetch": fetch_polymarket,
    },
    {
        "id": "bluesky",
        "name": "Bluesky",
        "kind": "社交网络",
        "home": "https://bsky.app/",
        "method": "公开 AppView · What's Hot 信息流",
        "hint": "Keyless；需要访问 public.api.bsky.app",
        "fetch": fetch_bluesky,
    },
    {
        "id": "telegram",
        "name": "Telegram",
        "kind": "公开频道",
        "home": "https://t.me/zaihuapd",
        "method": "Telegram 公开频道网页预览（t.me/s）",
        "hint": "Keyless；默认抓取 @zaihuapd，可用 TELEGRAM_CHANNELS 配置（逗号分隔，最多 5 个）",
        "fetch": fetch_telegram,
    },
    {
        "id": "stocktwits",
        "name": "StockTwits",
        "kind": "美股社区",
        "home": "https://stocktwits.com/",
        "method": "Trending Symbols API（需访问令牌）",
        "hint": "可选：配置 STOCKTWITS_ACCESS_TOKEN",
        "fetch": fetch_stocktwits,
    },
    {
        "id": "digg",
        "name": "Digg",
        "kind": "科技热榜",
        "home": "https://digg.com/",
        "method": "digg-pp-cli top（需安装 CLI）",
        "hint": "可选：npx -y @mvanhorn/printing-press-library install digg --cli-only",
        "fetch": fetch_digg,
    },
    {
        "id": "youtube",
        "name": "YouTube",
        "kind": "视频热榜",
        "home": "https://www.youtube.com/",
        "method": "YouTube Data API · mostPopular（需 YOUTUBE_API_KEY）",
        "hint": "可选：在 Google Cloud 启用 YouTube Data API v3 并配置 YOUTUBE_API_KEY",
        "fetch": fetch_youtube,
    },
    {
        "id": "x",
        "name": "X",
        "kind": "社交网络",
        "home": "https://x.com/",
        "method": "X API · 趋势话题（需 X_BEARER_TOKEN）",
        "hint": "可选：在仓库 Secrets 配置 X_BEARER_TOKEN",
        "fetch": fetch_x,
    },
]

# Sources last30days-skill supports that are not generic public hot lists.
DISABLED_SOURCES: list[dict[str, str]] = [
    {"id": "tiktok", "name": "TikTok", "reason": "需要 ScrapeCreators API Key（last30days 中为可选源）"},
    {"id": "instagram", "name": "Instagram", "reason": "需要 ScrapeCreators API Key（last30days 中为可选源）"},
    {"id": "threads", "name": "Threads", "reason": "需要 ScrapeCreators API Key"},
    {"id": "pinterest", "name": "Pinterest", "reason": "需要 ScrapeCreators API Key"},
    {"id": "xiaohongshu", "name": "小红书", "reason": "需要小红书 API 配置（XIAOHONGSHU_API_BASE）"},
    {"id": "truthsocial", "name": "Truth Social", "reason": "需要 TRUTHSOCIAL_TOKEN"},
    {"id": "linkedin", "name": "LinkedIn", "reason": "定向人物/公司源，无公开热榜"},
    {"id": "trustpilot", "name": "Trustpilot", "reason": "定向公司评分源，无通用热榜"},
    {"id": "amazon", "name": "Amazon", "reason": "定向商品源，无通用热榜"},
    {"id": "meta_ads", "name": "Meta Ads", "reason": "定向广告源，无通用热榜"},
    {"id": "jobs", "name": "招聘信号", "reason": "定向公司招聘源，无通用热榜"},
    {"id": "perplexity", "name": "Perplexity", "reason": "需 API Key 的研究增强源，非热榜"},
    {"id": "podcasts", "name": "播客", "reason": "需 yt-dlp 按主题搜索，无通用热榜"},
]


def source_status(defn: dict[str, Any], *, status: str, count: int = 0, error: str = "", duration_ms: int = 0) -> dict[str, Any]:
    return {
        "id": defn["id"],
        "name": defn["name"],
        "kind": defn.get("kind", ""),
        "home": defn.get("home", ""),
        "method": defn.get("method", ""),
        "status": status,
        "count": count,
        "error": error,
        "hint": defn.get("hint", ""),
        "duration_ms": duration_ms,
    }


def collect_sources(
    *,
    only: list[str] | None = None,
    max_workers: int = 8,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch every selected source concurrently.

    Returns ``(source_statuses, items)``. Statuses preserve registry order; items
    are grouped in the same order for later rank assignment.
    """
    from concurrent.futures import ThreadPoolExecutor

    defs = FETCHERS
    if only:
        wanted = {s.strip().lower() for s in only if s.strip()}
        defs = [d for d in defs if d["id"].lower() in wanted]
        if not defs:
            raise SystemExit(f"No known sources matched --only={','.join(only)}")

    def run_one(defn: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        started = time.monotonic()
        try:
            items = defn["fetch"]()
            duration = int((time.monotonic() - started) * 1000)
            if not items:
                return source_status(defn, status="empty", error="请求成功但没有解析到条目", duration_ms=duration), []
            return source_status(defn, status="ok", count=len(items), duration_ms=duration), items
        except SourceSkipped as exc:
            duration = int((time.monotonic() - started) * 1000)
            return source_status(defn, status="skipped", error=str(exc), duration_ms=duration), []
        except Exception as exc:  # isolate every source failure
            duration = int((time.monotonic() - started) * 1000)
            return source_status(defn, status="error", error=_error_detail(exc), duration_ms=duration), []

    results: dict[str, tuple[dict[str, Any], list[dict[str, Any]]]] = {}
    workers = max(1, min(int(max_workers), len(defs))) if defs else 1
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run_one, defn): defn["id"] for defn in defs}
        for future, source_id in futures.items():
            try:
                results[source_id] = future.result()
            except Exception as exc:  # defensive: run_one should never raise
                defn = next(d for d in defs if d["id"] == source_id)
                results[source_id] = (
                    source_status(defn, status="error", error=_error_detail(exc)),
                    [],
                )

    statuses: list[dict[str, Any]] = []
    all_items: list[dict[str, Any]] = []
    for defn in defs:
        status, items = results.get(defn["id"], (source_status(defn, status="error", error="missing result"), []))
        statuses.append(status)
        for index, item in enumerate(items, start=1):
            enriched = dict(item)
            enriched["rank"] = index
            enriched["source_name"] = defn["name"]
            all_items.append(enriched)
    return statuses, all_items
