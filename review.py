# -*- coding: utf-8 -*-
import json
import pathlib

src = pathlib.Path("out/eval_answers_result2.jsonl")
rows = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
lines = []
for r in rows:
    lines.append("=" * 72)
    lines.append(f"{r['id']} | {r['status']} | ожидалось {r['expected_doc_ids']} | получено {r['sources']}")
    lines.append((r.get("answer") or "(пусто)")[:400])
out = pathlib.Path("answers_review.txt")
out.write_text("\n".join(lines), encoding="utf-8")
print("готово:", out.resolve())