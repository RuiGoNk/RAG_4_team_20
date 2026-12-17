# -*- coding: utf-8 -*-
"""Печатает ответы двух прогонов рядом: python compare_answers.py tag1 tag2"""
import json
import pathlib
import sys

OUT = pathlib.Path("out")
if len(sys.argv) < 3:
    print("использование: python compare_answers.py <tag1> <tag2>")
    raise SystemExit(1)

left, right = sys.argv[1], sys.argv[2]


def load(tag):
    path = OUT / f"eval_{tag}.jsonl"
    if not path.exists():
        raise SystemExit(f"нет файла {path}")
    return {row["id"]: row for row in
            (json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip())}


a, b = load(left), load(right)
for qid in sorted(set(a) & set(b)):
    ra, rb = a[qid], b[qid]
    if ra.get("status") != "answered" and rb.get("status") != "answered":
        continue
    print("=" * 100)
    print(f"{qid} | {left}: {ra.get('status')} ({ra.get('latency_ms')} мс) "
          f"| {right}: {rb.get('status')} ({rb.get('latency_ms')} мс)")
    print(f"-- {left}:")
    print("   " + (ra.get("answer") or "(пусто)")[:450].replace("\n", "\n   "))
    print(f"-- {right}:")
    print("   " + (rb.get("answer") or "(пусто)")[:450].replace("\n", "\n   "))