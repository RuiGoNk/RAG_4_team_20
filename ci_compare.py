# -*- coding: utf-8 -*-
"""Сравнение двух прогонов с bootstrap CI: python ci_compare.py tag1 tag2 [--metric numbers|terms]"""
import json
import pathlib
import random
import re
import statistics
import sys

OUT = pathlib.Path("out")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
WORD = re.compile(r"[а-яёa-z]{4,}")
STOP = {"какой", "какая", "какие", "каков", "сколько", "можно", "нужно", "также",
        "более", "менее", "должен", "должна", "должны", "этого", "этому", "через",
        "после", "перед", "если", "чтобы", "быть", "есть", "этот", "этом"}
SEED, RESAMPLES = 42, 1000

args = [a for a in sys.argv[1:] if not a.startswith("--")]
metric = "numbers"
if "--metric" in sys.argv:
    metric = sys.argv[sys.argv.index("--metric") + 1]
if len(args) < 2:
    print("использование: python ci_compare.py tag1 tag2 [--metric numbers|terms]")
    raise SystemExit(1)


def load(tag):
    path = OUT / f"eval_{tag}.jsonl"
    if not path.exists():
        raise SystemExit(f"нет {path}")
    return {r["id"]: r for r in
            (json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip())}


def score(row):
    """Прокси-качество одного ответа: покрытие чисел или терминов эталона."""
    if row.get("status") != "answered":
        return 0.0
    ref = row.get("reference_answer") or ""
    ans = row.get("answer") or ""
    if metric == "numbers":
        ref_set = {n.replace(",", ".") for n in NUMBER.findall(ref)}
        ans_set = {n.replace(",", ".") for n in NUMBER.findall(ans)}
        return len(ref_set & ans_set) / len(ref_set) if ref_set else 0.0
    ref_set = {w[:5] for w in WORD.findall(ref.lower()) if w not in STOP}
    ans_set = {w[:5] for w in WORD.findall(ans.lower()) if w not in STOP}
    return len(ref_set & ans_set) / len(ref_set) if ref_set else 0.0


a, b = load(args[0]), load(args[1])
ids = sorted(set(a) & set(b))
sa, sb = [score(a[i]) for i in ids], [score(b[i]) for i in ids]
diffs = [x - y for x, y in zip(sa, sb)]


def mean(values):
    return statistics.mean(values) if values else 0.0


random.seed(SEED)
boot = []
for _ in range(RESAMPLES):
    sample = [diffs[random.randrange(len(diffs))] for _ in range(len(diffs))]
    boot.append(mean(sample))
boot.sort()
lo, hi = boot[int(0.025 * RESAMPLES)], boot[int(0.975 * RESAMPLES) - 1]

print(f"метрика: {metric} | вопросов: {len(ids)}")
print(f"{args[0]:28s}: {mean(sa):.3f}")
print(f"{args[1]:28s}: {mean(sb):.3f}")
print(f"разница (a - b)         : {mean(diffs):+.3f}")
print(f"95% CI (bootstrap, {RESAMPLES}): [{lo:+.3f}; {hi:+.3f}]")
print()
if lo <= 0 <= hi:
    print("ВЫВОД: интервал содержит 0 → разница в пределах шума.")
    print("        Утверждать «лучше/хуже» на этих данных нельзя.")
else:
    print("ВЫВОД: интервал не содержит 0 → разница значима на 95% уровне.")

worse = [i for i, d in zip(ids, diffs) if d < 0]
better = [i for i, d in zip(ids, diffs) if d > 0]
print(f"\nлучше в {args[0]}: {len(better)} {better}")
print(f"хуже  в {args[0]}: {len(worse)} {worse}")