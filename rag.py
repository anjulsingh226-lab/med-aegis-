"""Tiny pure-Python retriever (TF-IDF + cosine similarity) over trusted source documents."""
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

from .stopwords import ENGLISH_STOP_WORDS

_WORD = re.compile(r"[a-z0-9]+")
_STOP = set(ENGLISH_STOP_WORDS) | {"tell", "explain", "please", "according", "give", "know", "does", "did", "say", "says", "recommend", "recommended", "recommends", "long", "consider", "considered", "product", "need"}


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    return word


def tokenize(text: str) -> List[str]:
    tokens = []
    for w in _WORD.findall(text.lower()):
        if w in _STOP:
            continue
        if len(w) < 2 and not w.isdigit():
            continue
        tokens.append(_stem(w))
    return tokens


def split_sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def split_into_chunks(text: str, max_chars: int = 700) -> List[str]:
    chunks, current = [], ""
    for sentence in split_sentences(text):
        if current and len(current) + len(sentence) + 1 > max_chars:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return chunks


@dataclass
class Chunk:
    title: str
    url: str
    text: str
    sample: bool = False


@dataclass
class Hit:
    chunk: Chunk
    score: float


class Retriever:
    def __init__(self, docs_dir: Path):
        self.chunks: List[Chunk] = []
        for path in sorted(Path(docs_dir).glob("*.json")):
            doc = json.loads(path.read_text(encoding="utf-8"))
            for piece in split_into_chunks(doc["text"]):
                self.chunks.append(
                    Chunk(doc["title"], doc["url"], piece, bool(doc.get("sample", False)))
                )
        if not self.chunks:
            raise RuntimeError(
                f"No documents found in {docs_dir}. Run `python -m app.ingest` first."
            )
        counts = [Counter(tokenize(f"{c.title} {c.text}")) for c in self.chunks]
        n = len(counts)
        df: Counter = Counter()
        for c in counts:
            df.update(c.keys())
        self.idf: Dict[str, float] = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}
        self.vectors = [self._vector(c) for c in counts]

    def _vector(self, counts: Counter) -> Dict[str, float]:
        weights = {t: (1 + math.log(tf)) * self.idf[t] for t, tf in counts.items() if t in self.idf}
        norm = math.sqrt(sum(v * v for v in weights.values()))
        return {t: v / norm for t, v in weights.items()} if norm else {}

    def search(self, query: str, k: int = 4) -> List[Hit]:
        q = self._vector(Counter(tokenize(query)))
        if not q:
            return []
        scored = []
        for i, vec in enumerate(self.vectors):
            score = sum(w * vec.get(t, 0.0) for t, w in q.items())
            if score > 0:
                scored.append((score, i))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [Hit(self.chunks[i], float(score)) for score, i in scored[:k]]

    @staticmethod
    def coverage(query: str, hits: List[Hit], top_n: int = 2) -> float:
        """Share of the question's content words that appear in the best passages."""
        q_tokens = set(tokenize(query))
        if not q_tokens:
            return 0.0
        pool = set()
        for h in hits[:top_n]:
            pool |= set(tokenize(f"{h.chunk.title} {h.chunk.text}"))
        return len(q_tokens & pool) / len(q_tokens)
