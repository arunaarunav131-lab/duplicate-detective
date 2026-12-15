"""Compare endpoints, score the likely pairs and group them."""
from dataclasses import dataclass

import faiss
import numpy as np

from .embedders import TfidfEmbedder
from .models import Endpoint
from .text import intent, path_words, profile, words


@dataclass(frozen=True)
class Settings:
    semantic: float = 0.6
    path: float = 0.2
    fields: float = 0.2
    threshold: float = 0.4
    intent_penalty: float = 0.6   # multiplier when one endpoint reads and the other writes, etc.
    neighbours: int = 15


# Chosen by `eval/evaluate.py --tune` on samples/shop only. See the README.
TUNED = {
    "tfidf": Settings(semantic=0.6, path=0.2, fields=0.2, threshold=0.4),
    "minilm": Settings(semantic=0.6, path=0.3, fields=0.1, threshold=0.45),
}


@dataclass
class Pair:
    a: int
    b: int
    score: float
    signals: dict


class Detector:
    def __init__(self, endpoints: list[Endpoint], embedder=None, settings: Settings | None = None):
        self.endpoints = endpoints
        self.embedder = embedder or TfidfEmbedder()
        self.settings = settings or TUNED[self.embedder.name]
        self._paths = [set(path_words(e.path)) for e in endpoints]
        self._fields = [set(" ".join(words(f)) for f in e.inputs + e.outputs) - {""} for e in endpoints]
        self._intents = [intent(e) for e in endpoints]
        self.vectors, self.index = None, None
        if endpoints:
            texts = [profile(e) for e in endpoints]
            self.vectors = self.embedder.fit(texts).encode(texts)
            self.index = faiss.IndexFlatIP(self.vectors.shape[1])
            self.index.add(self.vectors)

    def compare(self, a: int, b: int) -> Pair:
        s = self.settings
        signals = {
            "semantic": float(np.clip(self.vectors[a] @ self.vectors[b], 0, 1)),
            "path": _overlap(self._paths[a], self._paths[b]),
            "fields": _overlap(self._fields[a], self._fields[b]),
        }
        weights = {"semantic": s.semantic, "path": s.path, "fields": s.fields}
        if not self._fields[a] or not self._fields[b]:
            weights["fields"] = 0  # no evidence either way, so let the others decide
        total = sum(weights.values()) or 1
        score = sum(weights[k] * signals[k] for k in weights) / total
        signals["same_intent"] = self._intents[a] == self._intents[b]
        if not signals["same_intent"]:
            score *= s.intent_penalty
        return Pair(a, b, score, signals)

    def candidate_pairs(self) -> list[Pair]:
        """Use FAISS to pick each endpoint's nearest neighbours, then score those
        properly. Endpoints in the same repository are never compared."""
        if not self.endpoints:
            return []
        _, nearest = self.index.search(self.vectors, min(self.settings.neighbours + 1, len(self.endpoints)))
        keys = {
            (min(a, int(b)), max(a, int(b)))
            for a, row in enumerate(nearest) for b in row
            if b >= 0 and self.endpoints[a].repo != self.endpoints[int(b)].repo
        }
        return sorted((self.compare(a, b) for a, b in keys), key=lambda p: (-p.score, p.a, p.b))

    def groups(self, threshold: float | None = None) -> list[dict]:
        """Average-link clustering, strongest pairs first.

        Joining every pair above the threshold would let A~B and B~C pull in an
        unrelated A and C. Two groups merge only if their members match on average.
        """
        threshold = self.settings.threshold if threshold is None else threshold
        group_of = {i: [i] for i in range(len(self.endpoints))}
        for pair in self.candidate_pairs():
            if pair.score < threshold:
                break
            left, right = group_of[pair.a], group_of[pair.b]
            if left is right:
                continue
            scores = [self.compare(a, b).score for a in left for b in right]
            if np.mean(scores) >= threshold:
                left.extend(right)
                for member in right:
                    group_of[member] = left

        result = []
        for members in {id(g): g for g in group_of.values() if len(g) > 1}.values():
            pairs = [self.compare(a, b) for i, a in enumerate(members) for b in members[i + 1:]
                     if self.endpoints[a].repo != self.endpoints[b].repo]
            result.append({"members": sorted(members), "pairs": pairs,
                           "score": float(np.mean([p.score for p in pairs]))})
        return sorted(result, key=lambda g: -g["score"])

    def search(self, query: str, limit: int = 5) -> list[tuple[int, float]]:
        """'I am about to build X. Does it exist already?'"""
        text = " ".join(words(query))
        if not self.endpoints or not text:
            return []
        scores, nearest = self.index.search(self.embedder.encode([text]), min(limit, len(self.endpoints)))
        return [(int(i), float(s)) for i, s in zip(nearest[0], scores[0]) if i >= 0 and s > 0.05]


def _overlap(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0
