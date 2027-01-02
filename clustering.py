"""Bilingual-aware cross-source clustering helper for collect.py."""

from __future__ import annotations

import re
from typing import Any

_EN_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "you", "your", "our", "its", "his",
    "her", "their", "into", "over", "after", "before", "about", "what", "how",
    "why", "when", "where", "who", "which", "will", "can", "could", "would",
    "should", "may", "might", "more", "most", "new", "out", "all", "one",
    "two", "just", "now", "use", "using", "used", "via", "off", "get", "got",
})

_GENERIC_BUZZWORDS = frozenset({
    "ai", "llm", "llms", "model", "models", "open", "source", "opensource",
    "tech", "news", "update", "release", "launch", "announced", "paper",
    "artificial", "intelligence", "agent", "agents", "api", "app", "code",
    "模型", "开源", "发布", "更新", "人工", "工智", "智能", "技术", "科技",
    "新模", "大模", "一代", "功能", "工具", "使用", "支持", "正式",
})

ENTITY_ALIASES: dict[str, tuple[str, ...]] = {
    "ent:anthropic": ("anthropic", "克劳德"),
    "ent:claude": ("claude",),
    "ent:openai": ("openai", "chatgpt", "gpt"),
    "ent:microsoft": ("microsoft", "微软"),
    "ent:google": ("google", "谷歌"),
    "ent:gemini": ("gemini",),
    "ent:meta": ("meta",),
    "ent:nvidia": ("nvidia", "英伟达"),
    "ent:amd": ("amd", "超威"),
    "ent:apple": ("apple", "苹果"),
    "ent:tesla": ("tesla", "特斯拉"),
    "ent:optimus": ("optimus", "擎天柱"),
    "ent:spacex": ("spacex",),
    "ent:grok": ("grok",),
    "ent:deepseek": ("deepseek", "深度求索"),
    "ent:qwen": ("qwen", "通义"),
    "ent:trellis": ("trellis",),
    "ent:sift": ("sift",),
}

_ARXIV_RE = re.compile(r"\b(\d{4}\.\d{4,5})(?:v\d+)?\b", re.IGNORECASE)
_VERSION_ID_RE = re.compile(r"\b([a-z][a-z0-9]*(?:[-_.][a-z0-9]+)+)\b", re.IGNORECASE)
_MODEL_NUM_RE = re.compile(r"\b([a-z]{2,12}\s?\d+(?:\.\d+)?)\b", re.IGNORECASE)
_ASCII_WORD_RE = re.compile(r"[a-z0-9][a-z0-9+#.-]{2,}", re.IGNORECASE)
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]{2,}")


def extract_entities(title: str, url: str = "") -> set[str]:
    combined = f"{title} {url}".lower()
    entities: set[str] = set()
    for canonical, triggers in ENTITY_ALIASES.items():
        if any(t in combined for t in triggers):
            entities.add(canonical)
    for m in _ARXIV_RE.finditer(combined):
        entities.add(f"arxiv:{m.group(1)}")
    for m in _VERSION_ID_RE.finditer(title):
        token = m.group(1).lower().strip(".-_")
        if len(token) >= 4 and not token.startswith("http"):
            entities.add(f"id:{token}")
    for m in _MODEL_NUM_RE.finditer(title):
        norm = re.sub(r"\s+", "", m.group(1).lower())
        if norm not in {"v1", "v2", "v3", "2025", "2026", "2027"}:
            entities.add(f"id:{norm}")
    return entities


def title_tokens(title: str) -> set[str]:
    low = title.lower()
    tokens: set[str] = set()
    for m in _ASCII_WORD_RE.finditer(low):
        tok = m.group(0).strip(".-")
        if len(tok) >= 3 and tok not in _EN_STOPWORDS and tok not in _GENERIC_BUZZWORDS:
            tokens.add(tok)
    for run in _CJK_RUN_RE.findall(low):
        for i in range(len(run) - 1):
            bg = run[i : i + 2]
            if bg not in _GENERIC_BUZZWORDS:
                tokens.add(bg)
    return tokens


def similarity_score(
    left_tokens: set[str],
    right_tokens: set[str],
    left_entities: set[str],
    right_entities: set[str],
) -> float:
    ent_overlap = len(left_entities & right_entities)
    tok_overlap = len(left_tokens & right_tokens)
    specific_overlap = {
        e for e in (left_entities & right_entities)
        if e.startswith("arxiv:") or e.startswith("id:")
    }
    if specific_overlap and (ent_overlap >= 2 or tok_overlap >= 1):
        return 1.2 + 0.25 * ent_overlap + 0.1 * tok_overlap
    if ent_overlap >= 2:
        return 1.0 + 0.2 * ent_overlap + 0.08 * tok_overlap
    if len(left_tokens) < 2 or len(right_tokens) < 2 or tok_overlap < 2:
        return 0.0
    union = len(left_tokens | right_tokens)
    jaccard = tok_overlap / union if union else 0.0
    containment = tok_overlap / min(len(left_tokens), len(right_tokens))
    if jaccard >= 0.34 or (tok_overlap >= 3 and containment >= 0.55) or (len(left_tokens) <= 2 and containment >= 0.66):
        return jaccard + containment
    return 0.0


def build_clusters(items: list[dict[str, Any]], source_order: list[str] | None = None) -> list[dict[str, Any]]:
    ordered = sorted(items, key=lambda x: x.get("seq", 0))
    clusters: list[dict[str, Any]] = []
    for item in ordered:
        toks = title_tokens(item.get("title", ""))
        ents = extract_entities(item.get("title", ""), item.get("url", ""))
        if len(toks) < 2 and not ents:
            continue
        best_idx = -1
        best_score = 0.0
        for idx, cluster in enumerate(clusters):
            score = similarity_score(toks, cluster["tokens"], ents, cluster["entities"])
            if score > best_score:
                best_score = score
                best_idx = idx
        if best_idx >= 0 and best_score > 0.0:
            c = clusters[best_idx]
            c["items"].append(item)
            c["tokens"] |= toks
            c["entities"] |= ents
            c["sources"].add(item.get("source", ""))
        else:
            clusters.append({
                "items": [item],
                "tokens": set(toks),
                "entities": set(ents),
                "sources": {item.get("source", "")},
            })
    result: list[dict[str, Any]] = []
    for c in clusters:
        src_ids = {s for s in c["sources"] if s}
        if len(src_ids) < 2:
            continue
        seen: set[tuple[str, str]] = set()
        unique_items: list[dict[str, Any]] = []
        for m in sorted(c["items"], key=lambda x: (x.get("rank", 999), x.get("seq", 0))):
            key = (m.get("source", ""), m.get("url", ""))
            if key not in seen:
                seen.add(key)
                unique_items.append(m)
        lead = unique_items[0]
        min_rank = min(m.get("rank", 999) for m in unique_items)
        result.append({
            "title": lead.get("title", ""),
            "sources": sorted(src_ids, key=lambda s: source_order.index(s) if source_order and s in source_order else 999),
            "entities": sorted(c["entities"]),
            "items": unique_items[:8],
            "_sort": (-len(src_ids), min_rank, -len(unique_items)),
        })
    result.sort(key=lambda c: c["_sort"])
    for c in result:
        c.pop("_sort", None)
    return result[:10]
