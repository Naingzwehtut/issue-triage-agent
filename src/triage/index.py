"""BM25 index over existing issues, used to find likely duplicates."""

from __future__ import annotations

import math
import re
from collections import Counter

from .models import Issue

_TOKEN = re.compile(r"[a-z0-9_]+")
_STOP = frozenset(
    "a an and are as at be but by can do does for from has have how i if in is it its me my "
    "not of on or so that the this to was we when where which while with you your".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP and len(t) > 1]


class IssueIndex:
    def __init__(self, issues: list[Issue], k1: float = 1.4, b: float = 0.75):
        self.issues = issues
        self.k1, self.b = k1, b
        # Titles carry the most signal, so they are counted twice.
        self._docs = [tokenize(f"{i.title} {i.title} {i.body}") for i in issues]
        self._tf = [Counter(d) for d in self._docs]
        self._avgdl = (sum(map(len, self._docs)) / len(self._docs)) if self._docs else 1.0
        df: Counter[str] = Counter()
        for d in self._docs:
            df.update(set(d))
        n = len(self._docs)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(
        self, query: str, top_k: int = 5, exclude: int | None = None
    ) -> list[tuple[Issue, float]]:
        terms = tokenize(query)
        scored = []
        for i, issue in enumerate(self.issues):
            if issue.number == exclude:
                continue
            tf, dl = self._tf[i], len(self._docs[i])
            score = 0.0
            for t in terms:
                f = tf.get(t)
                if f:
                    denom = f + self.k1 * (1 - self.b + self.b * dl / self._avgdl)
                    score += self._idf[t] * f * (self.k1 + 1) / denom
            if score > 0:
                scored.append((issue, score))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    def get(self, number: int) -> Issue | None:
        return next((i for i in self.issues if i.number == number), None)
