#!/usr/bin/env python3
"""Replace only `select_answer` in task3/select.py with the new implementation."""
from pathlib import Path

TARGET = Path('/workspace/home/repo_a/task3/select.py')

NEW_CODE = '''RARE_MIN = 0.34
MAX_HITS = 10


def _sentence_candidates(question, hits, rejected):
    """Return (per_doc, rank1_doc). per_doc: {doc_id: [(score, rank, Sentence), ...]}"""
    qt = detect_type(question)
    terms = query_terms(question)
    per_doc: dict[str, list] = {}
    rank1_doc = None
    for i, hit in enumerate(hits):
        doc_id = str(_get(hit, "doc_id", "") or "")
        text = str(_get(hit, "text", "") or "")
        if not doc_id:
            continue
        rank = int(_get(hit, "rank", i + 1) or (i + 1))
        if rank1_doc is None:
            rank1_doc = doc_id
        if not text:
            continue
        if is_catalog(text):
            rejected.append("catalog")
            continue
        for sent in split_sentences(text):
            if is_enumeration(sent):
                rejected.append("enumeration")
                continue
            body = sent.lower()
            matched = [t for t in terms if t[:4] in body]
            if qt == "count":
                if not (number_unit_ok(sent) and matched):
                    rejected.append("no_number_unit")
                    continue
                reason = "number_unit"
            elif qt == "list":
                if len(matched) < 2:
                    rejected.append("weak_terms")
                    continue
                reason = "term_match"
            else:
                if not matched:
                    rejected.append("weak_terms")
                    continue
                reason = "term_match"
            score = (1.0 * len(matched)
                     + 0.5 * (len(matched) / max(1, len(terms)))
                     - 0.02 * (min(len(sent), 2000) / 100.0)
                     - 0.05 * rank)
            if reason == "number_unit":
                score += 0.6
            per_doc.setdefault(doc_id, []).append(
                (score, rank, Sentence(doc_id, sent, rank, score, reason)))
    return per_doc, rank1_doc


def _dedup(cands, rejected):
    seen: set[str] = set()
    uniq = []
    for c in sorted(cands, key=lambda x: -x[0]):
        key = _norm(c[2].text)[:80]
        if key in seen:
            rejected.append("duplicate")
            continue
        seen.add(key)
        uniq.append(c)
    return uniq


def select_answer(question: str, hits: list, max_sentences: int = 3,
                  multi_doc: bool = False) -> SelectionResult:
    qt = detect_type(question)
    terms = query_terms(question)
    rejected: list[str] = []
    hits = list(hits or [])[:MAX_HITS]

    if not hits:
        return SelectionResult(False, [], qt, ["no_hits"], None)

    # --- gate: coverage of question terms across the whole retrieved set
    alltext = " ".join(str(_get(h, "text", "") or "").lower() for h in hits)
    matched_terms = [t for t in terms if t[:4] in alltext]
    coverage = len(matched_terms) / max(1, len(terms))
    if coverage < RARE_MIN:
        return SelectionResult(False, [], qt, ["low_coverage"], None)
    if qt == "list" and len(matched_terms) < 2:
        return SelectionResult(False, [], qt, ["weak_terms"], None)

    per_doc, rank1_doc = _sentence_candidates(question, hits, rejected)

    # --- document choice: rank-1 wins; switch allowed only for count-type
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
        return SelectionResult(False, [], qt, rejected[:30], None)

    if multi_doc:
        order = [winner] + [d for d in per_doc if d != winner]
        picked = []
        for d in order[:3]:
            best = _dedup(per_doc[d], rejected)
            if best:
                picked.append(best[0])
        return SelectionResult(True, [c[2] for c in picked], qt, rejected[:30], winner)

    uniq = _dedup(per_doc[winner], rejected)
    if not uniq:
        return SelectionResult(False, [], qt, rejected[:30], winner)
    for d in per_doc:
        if d != winner:
            rejected.append("other_doc")
    picked = uniq[:max_sentences]
    picked.sort(key=lambda c: (c[1], c[2].text))
    return SelectionResult(True, [c[2] for c in picked], qt, rejected[:30], winner)
'''


def main() -> int:
    src = TARGET.read_text(encoding='utf-8')
    start = src.index('def select_answer(')
    end = src.index('\nif __name__')
    out = src[:start] + NEW_CODE + src[end:]
    TARGET.write_text(out, encoding='utf-8')
    print(f'patched {TARGET}: replaced {end - start} chars with {len(NEW_CODE)} chars')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
