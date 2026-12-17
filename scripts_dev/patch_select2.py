#!/usr/bin/env python3
"""Targeted second patch of task3/select.py.

Rewrites ONLY three pieces, everything else stays byte-identical:
  (a) URL penalty per sentence inside _sentence_candidates
  (b) chunk-level catalogue penalty (url_pen) inside _sentence_candidates
  (c) winner-selection block of select_answer (margin switch for ALL types)
"""
from pathlib import Path

TARGET = Path('/workspace/home/repo_a/task3/select.py')

# --------------------------------------------------------------------------- #
# (b) chunk-level catalogue penalty, declared before the sentence loop
# --------------------------------------------------------------------------- #
OLD_LOOP = '''            continue
        for sent in split_sentences(text):'''

NEW_LOOP = '''            continue
        url_pen = 1.0 if text.lower().count("http") >= 2 else 0.0
        for sent in split_sentences(text):'''

# --------------------------------------------------------------------------- #
# (a) per-sentence URL penalty + (b) chunk penalty, right before number_unit
# --------------------------------------------------------------------------- #
OLD_SCORE = '''                     - 0.05 * rank)
            if reason == "number_unit":
                score += 0.6'''

NEW_SCORE = '''                     - 0.05 * rank)
            score -= url_pen
            if "http" in body:
                score -= 0.8
            if reason == "number_unit":
                score += 0.6'''

# --------------------------------------------------------------------------- #
# (c) winner selection: margin switch allowed for every question type
# --------------------------------------------------------------------------- #
OLD_WINNER = '''    # --- document choice: rank-1 wins; switch allowed only for count-type
    #     when rank-1 doc has no number+unit sentence but another doc does
    winner = None
    if rank1_doc and per_doc.get(rank1_doc):
        winner = rank1_doc
    elif qt == "count":
        cands = [(d, v) for d, v in per_doc.items()
                 if d != rank1_doc and any(c[2].reason == "number_unit" for c in v)]
        if cands:
            winner = max(cands, key=lambda kv: sum(c[0] for c in kv[1]))[0]
            rejected.append("doc_switch:no_number_in_rank1")
    if not winner:
        return SelectionResult(False, [], qt, rejected[:30], None)'''

NEW_WINNER = '''    # --- document choice: rank-1 starts as winner; switching allowed for ALL
    #     question types when another doc is clearly better (+0.6 margin),
    #     plus the count-type rule: prefer a doc that has a number+unit sentence
    winner = None
    if rank1_doc and per_doc.get(rank1_doc):
        winner = rank1_doc
    if qt == "count":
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
                rejected.append("doc_switch:score_margin")
    if not winner:
        return SelectionResult(False, [], qt, rejected[:30], None)'''

PATCHES = [
    ('chunk_url_pen', OLD_LOOP, NEW_LOOP),
    ('sent_url_pen', OLD_SCORE, NEW_SCORE),
    ('winner_block', OLD_WINNER, NEW_WINNER),
]


def main() -> int:
    src = TARGET.read_text(encoding='utf-8')
    out = src
    for name, old, new in PATCHES:
        n = out.count(old)
        if n != 1:
            raise SystemExit(f'ERROR: anchor {name!r} found {n} times (expected 1)')
        out = out.replace(old, new)
        print(f'  patched {name}')
    if out == src:
        raise SystemExit('ERROR: nothing changed')
    TARGET.write_text(out, encoding='utf-8')
    print(f'patched {TARGET}: {len(src)} -> {len(out)} chars (+{len(out) - len(src)})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
