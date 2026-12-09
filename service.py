"""The whole question -> answer pipeline with guardrails and hallucination checks."""
import re
from typing import Dict, List, Optional, Tuple

from . import config, guardrails, llm
from .rag import Hit, Retriever, split_sentences, tokenize

DISCLAIMER = (
    "General health-awareness information from the listed sources. "
    "It is not medical advice. Please see a qualified health professional for personal concerns."
)
NOT_FOUND_MESSAGE = (
    "I couldn't find this in my trusted health-awareness sources, so I won't guess. "
    "Try rephrasing, or ask about a topic covered by the sources."
)

_retriever: Optional[Retriever] = None
_QUANTITY = re.compile(r"\b(how (much|many|long|often)|reading|level|limit|number|minutes|hours|percent)\b", re.I)
_LIST_Q = re.compile(r"\b(what|which) (\w+ ){0,2}(diseases?|types?|kinds?|examples?|conditions?)\b", re.I)
_LIST_SENT = re.compile(r"\b(such as|including|include|includes)\b", re.I)
_CONTINUATION = re.compile(r"^(these|this|they|such|it)\b", re.I)
_CITE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")


def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever(config.DOCS_DIR)
    return _retriever


def _response(status: str, answer: str, citations: Optional[List[dict]] = None, mode: str = "guardrail") -> Dict:
    return {
        "status": status,          # answered | refused | emergency | not_found
        "answer": answer,
        "citations": citations or [],
        "mode": mode,              # llm | extractive | guardrail
        "disclaimer": DISCLAIMER,
    }


def _citation(idx: int, hit: Hit) -> dict:
    return {
        "id": idx,
        "title": hit.chunk.title,
        "url": hit.chunk.url,
        "snippet": hit.chunk.text,
    }


def _extractive(question: str, hits: List[Hit]) -> Optional[Tuple[str, List[int]]]:
    """Builds an answer by copying the best-matching sentences from the sources."""
    q_tokens = set(tokenize(question))
    wants_number = bool(_QUANTITY.search(question))
    wants_list = bool(_LIST_Q.search(question))
    candidates = []
    for idx, hit in enumerate(hits[:3], 1):
        for order, sentence in enumerate(split_sentences(hit.chunk.text)):
            overlap = len(q_tokens & set(tokenize(sentence)))
            if overlap == 0:
                continue
            score = overlap + (0.5 if wants_number and re.search(r"\d", sentence) else 0)
            if wants_list and _LIST_SENT.search(sentence):
                score += 0.25
            candidates.append((score, -idx, -order, idx, order))
    if not candidates:
        return None
    best = sorted(candidates, reverse=True)[:3]
    chosen = {(c[3], c[4]) for c in best}
    # If a chosen sentence is followed by "These include ...", keep that continuation too.
    for _, _, _, idx, order in best:
        sentences = split_sentences(hits[idx - 1].chunk.text)
        if order + 1 < len(sentences) and _CONTINUATION.match(sentences[order + 1]):
            chosen.add((idx, order + 1))
    lines, used = [], []
    for idx, order in sorted(chosen):
        sentence = split_sentences(hits[idx - 1].chunk.text)[order]
        lines.append(f"{sentence} [{idx}]")
        if idx not in used:
            used.append(idx)
    return "\n".join(lines), used


def _cited_ids(text: str) -> List[int]:
    ids = []
    for group in _CITE.findall(text):
        ids.extend(int(x) for x in re.split(r"\s*,\s*", group))
    return ids


_NUM = re.compile(r"\d+(?:\.\d+)?")
_CITE_SPLIT = re.compile(r"((?:\[\d+(?:\s*,\s*\d+)*\]\s*)+)")
GROUNDING_MIN = 0.6  # share of an answer sentence's words that must appear in its cited source


def _grounded(text: str, hits: List[Hit]) -> bool:
    """Checks every sentence of an LLM answer against the passages it cites.

    A sentence passes only if it carries a citation, all numbers in it appear in the cited
    passage, and most of its content words appear in the cited passage.
    """
    parts = _CITE_SPLIT.split(text)
    checked = 0
    for i in range(0, len(parts), 2):
        claim = parts[i]
        cite_group = parts[i + 1] if i + 1 < len(parts) else ""
        tokens = set(tokenize(claim))
        if not tokens:
            continue
        ids = _cited_ids(cite_group)
        if not ids or any(n < 1 or n > len(hits) for n in ids):
            return False
        pool_text = " ".join(f"{hits[n - 1].chunk.title} {hits[n - 1].chunk.text}" for n in ids)
        pool = set(tokenize(pool_text))
        if any(n not in set(_NUM.findall(pool_text)) for n in _NUM.findall(claim)):
            return False
        if len(tokens & pool) / len(tokens) < GROUNDING_MIN:
            return False
        checked += 1
    return checked > 0


def answer_question(question: str, use_llm: bool = True) -> Dict:
    question = (question or "").strip()
    if not question:
        return _response("refused", "Please type a question.")
    question = question[: config.MAX_QUESTION_CHARS]

    # 1) Guardrails first
    guard = guardrails.check(question)
    if guard.blocked:
        return _response(guard.status, guard.message)

    # 2) Retrieve trusted passages
    retriever = get_retriever()
    hits = retriever.search(question, k=config.TOP_K)
    if (
        not hits
        or hits[0].score < config.MIN_SCORE
        or retriever.coverage(question, hits) < config.COVERAGE_MIN
    ):
        return _response("not_found", NOT_FOUND_MESSAGE)

    # 3) Generate with the LLM (if configured), then verify citations
    if use_llm and llm.is_enabled():
        text = llm.generate(question, hits)
        if text:
            if llm.NOT_FOUND_TOKEN in text:
                return _response("not_found", NOT_FOUND_MESSAGE)
            ids = _cited_ids(text)
            if ids and all(1 <= i <= len(hits) for i in ids) and _grounded(text, hits):
                used = sorted(set(ids))
                return _response(
                    "answered", text, [_citation(i, hits[i - 1]) for i in used], mode="llm"
                )
            # citations missing, invalid or not supported by the sources -> do not trust the model

    # 4) Extractive fallback: only sentences copied from the sources
    result = _extractive(question, hits)
    if result is None:
        return _response("not_found", NOT_FOUND_MESSAGE)
    text, used = result
    return _response("answered", text, [_citation(i, hits[i - 1]) for i in used], mode="extractive")
