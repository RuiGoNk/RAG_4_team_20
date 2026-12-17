# -*- coding: utf-8 -*-
"""Аудит ответов: полный текст + какие факты эталона найдены. Без обрезки."""
import json
import pathlib
import re
import sys

OUT = pathlib.Path("out")
tag = sys.argv[1] if len(sys.argv) > 1 else "bigwin"
path = OUT / f"eval_{tag}.jsonl"
if not path.exists():
    raise SystemExit(f"нет {path}")

NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
WORD = re.compile(r"[а-яёa-z]{4,}")
STOP = {"какой", "какая", "какие", "каков", "сколько", "можно", "нужно", "также",
        "более", "менее", "должен", "должна", "должны", "этого", "этому", "через",
        "после", "перед", "если", "чтобы", "быть", "есть", "этот", "этом"}

rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
lines = [f"# Аудит ответов: {tag}", ""]

for row in rows:
    qid = row["id"]
    ref = row.get("reference_answer") or ""
    answer = row.get("answer") or ""
    status = row.get("status")

    ref_numbers = {n.replace(",", ".") for n in NUMBER.findall(ref)}
    ans_numbers = {n.replace(",", ".") for n in NUMBER.findall(answer)}
    found_numbers = sorted(ref_numbers & ans_numbers)
    missed_numbers = sorted(ref_numbers - ans_numbers)

    ref_stems = {w[:5] for w in WORD.findall(ref.lower()) if w not in STOP}
    ans_stems = {w[:5] for w in WORD.findall(answer.lower()) if w not in STOP}
    term_cover = len(ref_stems & ans_stems) / len(ref_stems) if ref_stems else 0.0

    lines.append("=" * 90)
    lines.append(f"## {qid} | {status} | термины эталона: {term_cover:.0%}")
    if ref_numbers:
        lines.append(f"числа эталона: найдено {len(found_numbers)}/{len(ref_numbers)}")
        if found_numbers:
            lines.append(f"  ✅ {', '.join(found_numbers)}")
        if missed_numbers:
            lines.append(f"  ❌ {', '.join(missed_numbers)}")
    lines.append(f"\nЭТАЛОН: {ref}\n")
    lines.append(f"ОТВЕТ ({len(answer)} симв.):\n{answer}\n")

OUT.joinpath(f"audit_{tag}.md").write_text("\n".join(lines), encoding="utf-8")
print(f"готово: out/audit_{tag}.md")

# краткая сводка по числам
print("\nвопрос | числа эталона | термины")
for row in rows:
    if row.get("status") != "answered":
        continue
    ref = row.get("reference_answer") or ""
    answer = row.get("answer") or ""
    ref_n = {n.replace(",", ".") for n in NUMBER.findall(ref)}
    ans_n = {n.replace(",", ".") for n in NUMBER.findall(answer)}
    cover = len(ref_n & ans_n) / len(ref_n) if ref_n else 1.0
    ref_s = {w[:5] for w in WORD.findall(ref.lower()) if w not in STOP}
    ans_s = {w[:5] for w in WORD.findall(answer.lower()) if w not in STOP}
    tcov = len(ref_s & ans_s) / len(ref_s) if ref_s else 1.0
    flag = "  <<< проверь" if (cover == 0 and ref_n) else ""
    print(f"  {row['id']}: числа {cover:.0%} | термины {tcov:.0%}{flag}")