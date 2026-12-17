# -*- coding: utf-8 -*-
import json
import pathlib

from task2.search import load_default_corpus

QUESTIONS = pathlib.Path("eval_questions_A.jsonl")
K = 20

rows = [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()]
answerable = [r for r in rows if r.get("expected_doc_ids")]
corpus = load_default_corpus()

hit5 = hit10 = hit20 = 0
mrr = 0.0
short_returns = []
detail = []

for row in answerable:
    gold = set(row["expected_doc_ids"])
    hits, _ = corpus.search(row["question"], K)
    doc_ids = [getattr(h, "doc_id", None) for h in hits]
    ranks = [i + 1 for i, d in enumerate(doc_ids) if d in gold]
    best = min(ranks) if ranks else None
    hit5 += int(best is not None and best <= 5)
    hit10 += int(best is not None and best <= 10)
    hit20 += int(best is not None and best <= 20)
    if best:
        mrr += 1 / best
    if len(hits) < 5:
        short_returns.append((row["id"], len(hits)))
    detail.append((row["id"], len(gold), best, len(hits), sorted(gold)))

n = len(answerable)
print(f"вопросов с эталоном: {n} | k={K}\n")
print(f"hit@5  : {hit5}/{n}  = {hit5/n:.3f}")
print(f"hit@10 : {hit10}/{n}  = {hit10/n:.3f}")
print(f"hit@20 : {hit20}/{n}  = {hit20/n:.3f}")
print(f"MRR    : {mrr/n:.3f}")
print(f"\nвернулось меньше 5 кандидатов: {len(short_returns)} → {short_returns}")

missing = [d for d in detail if d[2] is None]
low = [d for d in detail if d[2] is not None and d[2] > 5]
print(f"\nэталона нет даже в топ-{K}: {len(missing)} → {[d[0] for d in missing]}")
print(f"эталон ниже 5-го места (потенциал rerank): {len(low)}")
for qid, need, best, got, gold in low:
    print(f"  {qid}: нужно {need} док., лучший на месте {best}, вернулось {got} | gold={gold}")