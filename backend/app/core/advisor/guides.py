"""Guide_Library index and BM25 search (Requirement 11.6)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml
from rank_bm25 import BM25Okapi

from app.config import get_settings

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "and", "or", "to", "of", "in", "on", "for", "is", "it", "my", "i", "do", "how", "what",
         "when", "should", "can", "be", "are", "with", "at", "by", "this", "that", "you", "your"}


def stem(t: str) -> str:
    for suffix in ("ing", "ers", "er", "ed", "es", "s"):
        if len(t) > len(suffix) + 3 and t.endswith(suffix):
            return t[: -len(suffix)]
    return t


def tokens(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN.findall(text.lower()) if t not in _STOP]


@dataclass(frozen=True)
class Guide:
    slug: str
    title: str
    source_url: str
    topics: str
    body: str


@dataclass(frozen=True)
class GuideHit:
    slug: str
    title: str
    source_url: str
    excerpt: str
    score: float

    def to_json(self) -> dict:
        return dict(self.__dict__)


def load_guides(directory: Path) -> list[Guide]:
    guides = []
    for path in sorted(directory.glob("*.md")):
        _, front, body = path.read_text().split("---", 2)
        meta = yaml.safe_load(front)
        guides.append(Guide(path.stem, meta["title"], meta["source_url"], meta.get("topics", ""), body.strip()))
    return guides


class GuideIndex:
    def __init__(self, guides: list[Guide]):
        self.guides = guides
        # Title and topics are repeated so they weigh more than body text.
        self._bm25 = BM25Okapi([tokens(f"{g.title} {g.title} {g.topics} {g.topics} {g.body}") for g in guides])

    def search(self, query: str, k: int = 3) -> list[GuideHit]:
        q = tokens(query)
        if not q:
            return []
        scores = self._bm25.get_scores(q)
        ranked = sorted(range(len(self.guides)), key=lambda i: -scores[i])
        hits = []
        for i in ranked[:k]:
            if scores[i] <= 0:
                break
            g = self.guides[i]
            hits.append(GuideHit(g.slug, g.title, g.source_url, g.body[:900], float(scores[i])))
        return hits


@lru_cache
def get_guide_index() -> GuideIndex:
    return GuideIndex(load_guides(get_settings().data_dir / "guides"))


def search_guides(query: str, k: int = 3) -> list[GuideHit]:
    return get_guide_index().search(query, k)
