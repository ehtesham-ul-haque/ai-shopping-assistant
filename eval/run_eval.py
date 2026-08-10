"""Retrieval + routing evaluation harness. Dependency-free besides httpx (already
installed for the backend). Calls the running API — it does not import app code
directly, so it tests the same thing a real client would see.

Run:  cd backend && python ../eval/run_eval.py
Override the API base with:  API_BASE=http://localhost:8001 python ../eval/run_eval.py

Two metrics, matching the two things CLAUDE.md's RULE 3 cares about:
  Phase 2 - retrieval recall: does POST /api/search/semantic surface the right
            product for a meaning-based question? (cases tagged phase 2)
  Phase 3 - routing accuracy: does POST /api/chat pick the right TOOL for a
            question — SQL for facts, vector search for meaning, compare for
            named products, no tool for general knowledge? (cases tagged phase 3)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx

# Windows terminals often default to a non-UTF-8 codepage; golden questions
# include Bengali, so force UTF-8 stdout instead of crashing mid-report.
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

API_BASE = os.environ.get("API_BASE", "http://localhost:8000")
GOLDEN_FILE = Path(__file__).resolve().parent / "golden_questions.json"
TOP_K = int(os.environ.get("EVAL_TOP_K", "5"))


def load_cases() -> list[dict]:
    payload = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
    return payload["cases"]


def fetch_sku_map(client: httpx.Client) -> dict[int, str]:
    """product id -> sku, used to compare semantic search hits against golden SKUs."""
    resp = client.get(f"{API_BASE}/api/products", params={"limit": 100})
    resp.raise_for_status()
    return {p["id"]: p["sku"] for p in resp.json()}


def resolve_extremum_targets(client: httpx.Client, rule: dict) -> list[str]:
    """Compute the correct SKU(s) for a superlative question ("cheapest", "best
    battery") straight from the live catalogue, instead of a number hardcoded
    when the catalogue was five products. Ties all count as correct."""
    resp = client.get(f"{API_BASE}/api/products", params={**rule["params"], "limit": 100})
    resp.raise_for_status()
    products = resp.json()
    if not products:
        return []

    field = rule.get("field")
    spec_field = rule.get("spec_field")

    def value(p: dict) -> float | None:
        if spec_field:
            v = (p.get("specs") or {}).get(spec_field)
        else:
            v = p.get(field)
        return float(v) if v is not None else None

    scored = [(value(p), p["sku"]) for p in products if value(p) is not None]
    if not scored:
        return []
    best = max(v for v, _ in scored) if rule["direction"] == "max" else min(v for v, _ in scored)
    return [sku for v, sku in scored if v == best]


def run_search_knowledge_case(client: httpx.Client, case: dict, sku_map: dict[int, str]) -> tuple[bool, str]:
    resp = client.post(f"{API_BASE}/api/search/semantic", json={"query": case["question"], "top_k": TOP_K})
    resp.raise_for_status()
    hits = resp.json()["results"]
    hit_skus = {sku_map.get(h["product_id"]) for h in hits}

    if "rule" in case:
        expected = resolve_extremum_targets(client, case["rule"])
    else:
        expected = case["expected_products"]

    if not expected:
        return True, "no expected product (skipped check)"
    matched = hit_skus & set(expected)
    return bool(matched), f"expected {expected}, got {sorted(s for s in hit_skus if s)}"


def run_routing_case(client: httpx.Client, case: dict) -> tuple[bool, str]:
    """Does POST /api/chat call the right tool (or no tool) for this question?

    A fresh session per case — reusing one would let earlier turns' memory bias
    routing, which is exactly the confound a routing-accuracy test must avoid.
    """
    resp = client.post(f"{API_BASE}/api/chat", json={"message": case["question"]})
    resp.raise_for_status()
    body = resp.json()
    called = {t["name"] for t in body.get("tools_used", [])}

    expected = case["expected_tool"]
    if expected == "none":
        passed = not called
    else:
        passed = expected in called

    detail = f"expected tool '{expected}', called {sorted(called) or ['none']}"
    return passed, detail


def print_report(title: str, results: list[tuple[dict, bool, str]]) -> None:
    print(f"\n{'ID':<4}{'Lang':<6}{'Result':<8}Question")
    print("-" * 70)
    for case, passed, detail in results:
        mark = "PASS" if passed else "FAIL"
        print(f"{case['id']:<4}{case['language']:<6}{mark:<8}{case['question'][:45]}")
        if not passed:
            print(f"      {detail}")

    total = len(results)
    hits = sum(1 for _, passed, _ in results if passed)
    en_cases = [p for c, p, _ in results if c["language"] == "en"]
    bn_cases = [p for c, p, _ in results if c["language"] == "bn"]

    print(f"\n--- {title} ---")
    print(f"Overall: {hits}/{total} ({hits / total:.0%})" if total else "No testable cases.")
    print(f"English: {sum(en_cases) / len(en_cases):.0%}" if en_cases else "English: n/a")
    print(f"Bengali: {sum(bn_cases) / len(bn_cases):.0%}" if bn_cases else "Bengali: n/a")


def main() -> None:
    cases = load_cases()
    with httpx.Client(timeout=60.0) as client:
        try:
            sku_map = fetch_sku_map(client)
        except httpx.HTTPError as exc:
            print(f"Cannot reach API at {API_BASE} ({exc}). Is uvicorn running?")
            sys.exit(1)

        retrieval_cases = [c for c in cases if c.get("phase") == 2]
        routing_cases = [c for c in cases if c.get("phase") == 3]

        retrieval_results = [
            (case, *run_search_knowledge_case(client, case, sku_map)) for case in retrieval_cases
        ]
        routing_results = [(case, *run_routing_case(client, case)) for case in routing_cases]

    print_report("Phase 2 retrieval recall", retrieval_results)
    print_report("Phase 3 routing accuracy", routing_results)


if __name__ == "__main__":
    main()
