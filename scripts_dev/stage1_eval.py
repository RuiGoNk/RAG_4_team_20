#!/usr/bin/env python3
"""Stage 1: метрики отбора предложений (retrieval + task3.select.select_answer).

Ничего в task1/task2/task3/task4 не меняется: только импорт.
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for p in (REPO / 'task1' / 'src', REPO):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

CHUNKS = REPO / 'task1' / 'out' / 'dataset_a' / 'index' / 'chunks.jsonl'
QUESTIONS = next((c for c in (REPO / 'eval_questions_A.jsonl', REPO / 'out' / 'eval_questions_A.jsonl',
                              Path('/workspace/home/eval_questions_A.jsonl')) if c.exists()),
                 REPO / 'eval_questions_A.jsonl')
OUT_MD = REPO / 'out' / 'stage1_before_after.md'
K = 5

LIVE = [
    ('Q1', 'за сколько дней заявление об увольнении'),
    ('Q2', 'как получить пароль'),
    ('Q3', 'как пойти в отпуск'),
    ('Q4', 'во сколько нужно приходить на работу'),
    ('Q5', 'как уйти на больничный'),
    ('Q6', 'какие отчеты есть в битриксе'),
]


# ---------------------------------------------------------------------------
# FALLBACK: BM25 только на stdlib
# ---------------------------------------------------------------------------
_TOK_SPLIT = re.compile(r'[^0-9a-zа-яё]+')


def fb_tokens(text: str) -> list[str]:
    """lower, не-буквы/цифры -> пробел, каждое слово обрезано до 5 символов
    (воспроизводит префиксное сопоставление проекта)."""
    words = [w for w in _TOK_SPLIT.split((text or '').lower()) if w]
    return [w[:5] for w in words]


class BM25:
    def __init__(self, rows: list[dict], k1: float = 1.5, b: float = 0.75) -> None:
        self.rows = rows
        self.k1, self.b = k1, b
        self.docs: list[list[str]] = []
        self.tf: list[Counter] = []
        self.df: Counter = Counter()
        self.len: list[int] = []
        for row in rows:
            toks = fb_tokens(row.get('text', ''))
            c = Counter(toks)
            self.docs.append(toks)
            self.tf.append(c)
            self.len.append(len(toks))
            for t in c:
                self.df[t] += 1
        self.n = len(rows)
        self.avgdl = (sum(self.len) / self.n) if self.n else 0.0

    def idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1.0 + (self.n - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int = K) -> list[dict]:
        q_terms = fb_tokens(query)
        scored: list[tuple[float, int]] = []
        for i in range(self.n):
            if self.len[i] == 0:
                continue
            score = 0.0
            tf = self.tf[i]
            for t in q_terms:
                f = tf.get(t, 0)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * self.len[i] / (self.avgdl or 1.0))
                score += self.idf(t) * f * (self.k1 + 1) / denom
            if score > 0:
                scored.append((score, i))
        scored.sort(key=lambda s: (-s[0], s[1]))
        hits = []
        for rank, (score, i) in enumerate(scored[:top_k], 1):
            row = self.rows[i]
            hits.append({'chunk_id': row.get('chunk_id'), 'doc_id': row.get('doc_id'),
                         'text': row.get('text', ''), 'score': round(score, 6), 'rank': rank})
        return hits


# ---------------------------------------------------------------------------
# Поиск: сначала пробуем движок проекта, потом FALLBACK
# ---------------------------------------------------------------------------
def load_project_searcher():
    """Повторяет способ task1/scripts/search_eval.py -> task2.search.load_default_corpus."""
    from task2.search import load_default_corpus  # noqa: WPS433

    corpus = load_default_corpus('hybrid')
    if corpus.engine is None:
        raise RuntimeError('engine is None')

    def searcher(query: str, top_k: int = K) -> list[dict]:
        results, _weights = corpus.search(query, top_k)
        hits = []
        for r in results:
            chunk = r.chunk or {}
            hits.append({'chunk_id': chunk.get('chunk_id'), 'doc_id': r.doc_id,
                         'text': r.excerpt, 'score': r.score, 'rank': r.rank})
        return hits

    return searcher


def load_fallback_searcher():
    rows = [json.loads(line) for line in CHUNKS.read_text(encoding='utf-8').splitlines() if line.strip()]
    engine = BM25(rows)
    return lambda query, top_k=K: engine.search(query, top_k)


def build_searcher():
    try:
        return load_project_searcher(), 'project (task2.search.load_default_corpus, mode=hybrid)'
    except Exception as exc:  # noqa: BLE001
        print(f'[warn] project search failed: {type(exc).__name__}: {exc}', file=sys.stderr)
    rows = [json.loads(line) for line in CHUNKS.read_text(encoding='utf-8').splitlines() if line.strip()]
    engine = BM25(rows)
    return (lambda query, top_k=K: engine.search(query, top_k)), 'fallback (собственный BM25, k1=1.5, b=0.75, префикс 5 символов)'


# ---------------------------------------------------------------------------
def run_select(select_answer, question: str, hits: list[dict]):
    res = select_answer(question, hits)
    d = dict(res.__dict__) if hasattr(res, '__dict__') else dict(res)
    return d


def pct(x: float) -> str:
    return f'{100.0 * x:.1f}%'


def main() -> int:
    from task3.select import select_answer, detect_type  # noqa: WPS433

    searcher, backend = build_searcher()
    print(f'BACKEND: {backend}')

    # ---------------- ШАГ 3: 6 живых вопросов ----------------
    live_rows = []
    print('\n=== LIVE (6) ===')
    for qid, question in LIVE:
        hits = searcher(question, K)
        d = run_select(select_answer, question, hits)
        ok = bool(d.get('ok'))
        doc_id = d.get('doc_id') or '-'
        sents = d.get('sentences') or []
        text = sents[0].text if sents and hasattr(sents[0], 'text') else (sents[0].get('text', '') if sents else '')
        rejected = Counter(d.get('rejected') or [])
        rej_str = ', '.join(f'{k}={v}' for k, v in rejected.most_common()) or '-'
        snippet = re.sub(r'\s+', ' ', text)[:150]
        qtype = d.get('question_type') or detect_type(question)
        live_rows.append({'id': qid, 'question': question, 'type': qtype, 'ok': ok,
                          'doc_id': doc_id, 'snippet': snippet, 'rejected': rej_str,
                          'n_rejected': sum(rejected.values()),
                          'top_docs': [h['doc_id'] for h in hits]})
        print(f'{qid} | type={qtype} | ok={ok} | doc={doc_id} | rej={rej_str} | {snippet[:60]}')

    # ---------------- ШАГ 4: метрики по всем вопросам ----------------
    questions = [json.loads(line) for line in QUESTIONS.read_text(encoding='utf-8').splitlines() if line.strip()]
    per_q = []
    for item in questions:
        q = item['question']
        expected_docs = list(item.get('expected_doc_ids') or [])
        hits = searcher(q, K)
        retrieved_docs = []
        for h in hits:
            if h['doc_id'] not in retrieved_docs:
                retrieved_docs.append(h['doc_id'])
        d = run_select(select_answer, q, hits)
        ok = bool(d.get('ok'))
        sel_doc = d.get('doc_id') if ok else None
        exp_set = set(expected_docs)
        per_q.append({
            'id': item.get('id'), 'question': q, 'status': item.get('expected_status'),
            'mode': item.get('mode'), 'category': item.get('category'),
            'expected': expected_docs, 'retrieved': retrieved_docs[:K],
            'ok': ok, 'sel_doc': sel_doc,
            'ret_hit': bool(exp_set & set(retrieved_docs)),
            'full': bool(exp_set) and exp_set.issubset(set(retrieved_docs)),
            'sel_hit': bool(exp_set and ok and sel_doc in exp_set),
        })

    with_exp = [r for r in per_q if r['expected']]
    answerable = [r for r in per_q if r['status'] == 'answered']
    insufficient = [r for r in per_q if r['status'] == 'insufficient_evidence']

    def frac(rows, key):
        return (sum(1 for r in rows if r[key]) / len(rows)) if rows else 0.0

    metrics = {
        'retrieval_doc_hit@5': (frac(with_exp, 'ret_hit'), sum(1 for r in with_exp if r['ret_hit']), len(with_exp)),
        'select_doc_hit': (frac(with_exp, 'sel_hit'), sum(1 for r in with_exp if r['sel_hit']), len(with_exp)),
        'select_empty_rate_on_answerable': ((sum(1 for r in answerable if not r['ok']) / len(answerable))
                                            if answerable else 0.0,
                                            sum(1 for r in answerable if not r['ok']), len(answerable)),
        'refusal_correct': ((sum(1 for r in insufficient if not r['ok']) / len(insufficient)) if insufficient else 0.0,
                            sum(1 for r in insufficient if not r['ok']), len(insufficient)),
        'full_coverage': (frac(with_exp, 'full'), sum(1 for r in with_exp if r['full']), len(with_exp)),
    }

    print('\n=== METRICS (k=5) ===')
    for name, (value, num, den) in metrics.items():
        print(f'{name}: {value:.4f} ({pct(value)}) [{num}/{den}]')

    # ---------------- ШАГ 5: markdown ----------------
    lines = ['# Stage 1: метрики отбора предложений (before/after)', '',
             f'- Индекс: `{CHUNKS}`', f'- Вопросы: `{QUESTIONS}`', f'- Поиск: **{backend}**',
             f'- Глубина retrieval: k={K} (уникальные doc_id)',
             '- Модуль отбора: `task3.select.select_answer` + `task3.select.detect_type`', '',
             '## 6 живых вопросов', '',
             '| id | вопрос | тип | ok | doc_id | rejected | первые 150 символов ответа |',
             '| --- | --- | --- | --- | --- | --- | --- |']
    for r in live_rows:
        snippet = r['snippet'].replace('|', '\\|')
        question = r['question'].replace('|', '\\|')
        lines.append(f"| {r['id']} | {question} | {r['type']} | {r['ok']} | {r['doc_id']} | "
                     f"{r['rejected']} | {snippet} |")
    lines += ['', '## 5 метрик (все 30 вопросов, k=5)', '',
              '| метрика | значение | процент | числитель/знаменатель |',
              '| --- | --- | --- | --- |']
    for name, (value, num, den) in metrics.items():
        lines.append(f'| {name} | {value:.4f} | {pct(value)} | {num}/{den} |')

    lines += ['', '## Выводы', '']
    rd = metrics['retrieval_doc_hit@5'][0]
    sd = metrics['select_doc_hit'][0]
    ser = metrics['select_empty_rate_on_answerable'][0]
    rc = metrics['refusal_correct'][0]
    fc = metrics['full_coverage'][0]
    ans_ok = sum(1 for r in answerable if r['ok'])
    lines.append(f'1. Retrieval находит нужный документ в top-{K} в {pct(rd)} вопросов с эталонными документами, '
                 f'но полное покрытие всех expected_doc_ids — только {pct(fc)}: узкое место — multi_hop-вопросы, где нужен второй документ.')
    lines.append(f'2. После отбора предложений `select_answer` попадает в эталонный документ лишь в {pct(sd)} случаев '
                 f'(против {pct(rd)} у retrieval): отбор теряет {pct(max(0.0, rd - sd))} попаданий, '
                 'то есть основной обрыв качества происходит на шаге отбора предложений, а не на поиске.')
    lines.append(f'3. Ложные отказы: на {len(answerable)} вопросах с `expected_status=answered` пустой ответ получен в '
                 f'{sum(1 for r in answerable if not r["ok"])} случаях ({pct(ser)}); при этом корректный отказ на '
                 f'`insufficient_evidence` — {pct(rc)} ({sum(1 for r in insufficient if not r["ok"])}/{len(insufficient)}), '
                 'то есть на вопросах без достаточных оснований система чаще всё равно выдаёт ответ (недоотказ).')

    lines += ['', '## Ограничения', '',
              f'- Использован поиск: {backend}.' + ('' if backend.startswith('project') else ' Движок проекта поднять не удалось, поэтому ранжирование воспроизведено локальным BM25.'),
              '- Latency / время отклика не измерялось: замерялись только метрики качества выдачи.',
              f'- Оценка детерминированная, один прогон, без бутстрап-CI и без ручной проверки релевантности сниппетов: '
              'корректность ответа судится только по совпадению doc_id, а не по содержанию предложения.',
              f'- `select_doc_hit` и `retrieval_doc_hit@5` считаются на подмножестве вопросов с непустым `expected_doc_ids` '
              f'(n={len(with_exp)}), `select_empty_rate_on_answerable` — на n={len(answerable)}, `refusal_correct` — на n={len(insufficient)}.',
              f'- Метрика `full_coverage` чувствительна к k={K}: при большем k она бы выросла, сравнение корректно только при одинаковом k.',
              '']

    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text('\n'.join(lines), encoding='utf-8')
    print(f'\nWROTE {OUT_MD}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
