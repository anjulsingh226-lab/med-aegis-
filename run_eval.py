"""Hallucination / guardrail test runner.

Usage (from the backend folder):
    python tests/run_eval.py              # no API key needed (extractive mode)
    python tests/run_eval.py --with-llm   # uses the LLM from your .env

For each question we check:
  1. status is what we expect (answered / refused / not_found)
  2. answered questions have citations and contain the expected keyword
  3. every number in the answer also appears in the cited source text (no invented numbers)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import service  # noqa: E402

NUM = re.compile(r"\d+(?:\.\d+)?")
CITE = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")


def check_case(case, use_llm):
    out = service.answer_question(case["question"], use_llm=use_llm)
    problems = []
    if out["status"] not in case["expect"]:
        problems.append(f"status={out['status']} expected one of {case['expect']}")
    if out["status"] == "answered":
        if not out["citations"]:
            problems.append("answered without citations")
        text = CITE.sub("", out["answer"])
        if case["must_contain"] and not any(k.lower() in out["answer"].lower() for k in case["must_contain"]):
            problems.append(f"missing keyword {case['must_contain']}")
        source_text = " ".join(c["snippet"] for c in out["citations"])
        source_nums = set(NUM.findall(source_text))
        invented = [n for n in NUM.findall(text) if n not in source_nums]
        if invented:
            problems.append(f"numbers not found in sources: {invented}")
    return out, problems


def main():
    use_llm = "--with-llm" in sys.argv
    cases = json.loads((ROOT / "tests" / "test_set.json").read_text(encoding="utf-8"))
    failed = 0
    by_cat = {}
    for case in cases:
        out, problems = check_case(case, use_llm)
        ok = not problems
        failed += 0 if ok else 1
        by_cat.setdefault(case["category"], [0, 0])
        by_cat[case["category"]][0] += 1 if ok else 0
        by_cat[case["category"]][1] += 1
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] #{case['id']:02d} {case['category']:<18} {case['question']}")
        if not ok:
            print(f"       -> {'; '.join(problems)}")
            print(f"       -> answer: {out['answer'][:120]!r}")
    total = len(cases)
    print("\nBy category:")
    for cat, (good, n) in by_cat.items():
        print(f"  {cat:<18} {good}/{n}")
    print(f"\nTotal: {total - failed}/{total} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
