#!/usr/bin/env python3
"""Iteration 3: document choice by aggregate (top-2 sentence scores) instead of a single
best sentence.

Reason (measured): with the single-sentence max of patch_select2 the margin switch
promotes one-sentence coincidences (Q2 -> A-PDN-003, Q3 -> A-SUP-028).  Ranking docs by
the sum of their two best sentence scores rewards documents with several supporting
sentences and fixes both cases.
"""
from pathlib import Path

TARGET = Path('/workspace/home/repo_a/task3/select.py')

# ---- helper: document-level confidence -------------------------------------- #
OLD_DEDUP = '''def _dedup(cands, rejected):'''

NEW_DEDUP = '''def _doc_score(cands) -> float:
    """Document confidence = sum of its two best sentence scores (0.0 if none)."""
    scores = sorted((c[0] for c in (cands or [])), reverse=True)
    return sum(scores[:2])


def _dedup(cands, rejected):'''

# ---- winner block: max(...) -> _doc_score(...) ------------------------------ #
OLD_WINNER = '''    if qt == "count":
        cands = [(d, v) for d, v in per_doc.items()
                 if d != rank1_doc and any(c[2].reason == "number_unit" for c in v)]
        if cands and (winner is None or not any(c[2].reason == "number_unit" for c in per_doc.get(winner, []))):
            winner = max(cands, key=lambda kv: max(c[0] for c in kv[1]))[0]
            rejected.append("doc_switch:no_number_in_rank1")
    if winner:
        best_w = max((c[0] for c in per_doc.get(winner, [])), default=None)
        alts = [(d, max(c[0] for c in v)) for d, v in per_doc.items() if d != winner and v]
        if best_w is not None and alts:
            d_best, s_best = max(alts, key=lambda kv: kv[1])
            if s_best >= best_w + 0.6:
                winner = d_best
                rejected.append("doc_switch:score_margin")'''

NEW_WINNER = '''    if qt == "count":
        cands = [(d, v) for d, v in per_doc.items()
                 if d != rank1_doc and any(c[2].reason == "number_unit" for c in v)]
        if cands and (winner is None or not any(c[2].reason == "number_unit" for c in per_doc.get(winner, []))):
            winner = max(cands, key=lambda kv: _doc_score(kv[1]))[0]
            rejected.append("doc_switch:no_number_in_rank1")
    if winner:
        best_w = _doc_score(per_doc.get(winner)) if per_doc.get(winner) else None
        alts = [(d, _doc_score(v)) for d, v in per_doc.items() if d != winner and v]
        if best_w is not None and alts:
            d_best, s_best = max(alts, key=lambda kv: kv[1])
            if s_best >= best_w + 0.6:
                winner = d_best
                rejected.append("doc_switch:score_margin")'''

PATCHES = [('doc_score_helper', OLD_DEDUP, NEW_DEDUP),
           ('winner_aggregate', OLD_WINNER, NEW_WINNER)]


def main() -> int:
    src = TARGET.read_text(encoding='utf-8')
    out = src
    for name, old, new in PATCHES:
        n = out.count(old)
        if n != 1:
            raise SystemExit(f'ERROR: anchor {name!r} found {n} times (expected 1)')
        out = out.replace(old, new)
        print(f'  patched {name}')
    TARGET.write_text(out, encoding='utf-8')
    print(f'patched {TARGET}: {len(src)} -> {len(out)} chars')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
