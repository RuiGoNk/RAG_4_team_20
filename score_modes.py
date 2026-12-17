# -*- coding: utf-8 -*-
"""Сравнение режимов: авто-метрики против эталона + шаблон ручной оценки 0/1/2."""
import json
import pathlib
import re
import sys
import statistics

NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
WORD = re.compile(r"[а-яёa-z0-9]{4,}")
STOP = {
    "какой", "какая", "какие", "какого", "каков", "сколько", "можно", "нужно",
    "также", "более", "менее", "должен", "должна", "должны", "этого", "этому",
    "через", "после", "перед", "если", "чтобы", "быть", "есть", "этот", "этом",
    "общество", "работник", "работника", "организация",
}
_custom_tags = None
if "--tags" in sys.argv:
    _index = sys.argv.index("--tags") + 1
    if _index < len(sys.argv):
        _custom_tags = [item.strip() for item in sys.argv[_index].split(",") if item.strip()]

TAGS = ([(_tag, _tag) for _tag in _custom_tags] if _custom_tags else
        [("extractive", "без LLM"), ("qwen", "Qwen 2B (CPU)"), ("gigachat", "GigaChat-4")])
OUT_DIR = pathlib.Path("out")


def numbers(text):
    return {value.replace(",", ".") for value in NUMBER.findall(text or "")}


def stems(text):
    return {word[:5] for word in WORD.findall((text or "").lower()) if word not in STOP}


def load(tag):
    path = OUT_DIR / f"eval_{tag}.jsonl"
    if not path.exists():
        return None
    return {row["id"]: row for row in
            (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip())}


def main():
    data = {tag: load(tag) for tag, _ in TAGS}
    found = {tag: rows for tag, rows in data.items() if rows}
    if not found:
        print("Нет ни одного out/eval_<tag>.jsonl — сначала прогоны eval_modes.py")
        raise SystemExit(1)
    ids = sorted({qid for rows in found.values() for qid in rows})

    summary = {}
    for tag, rows in found.items():
        lat, num_cov, term_cov = [], [], []
        answered = refused = errors = 0
        for record in rows.values():
            lat.append(record.get("latency_ms") or 0)
            status = record.get("status")
            answered += int(status == "answered")
            refused += int(status == "insufficient_evidence")
            errors += int(status == "error")
            ref = record.get("reference_answer") or ""
            answer = record.get("answer") or ""
            if status == "answered":
                ref_numbers, answer_numbers = numbers(ref), numbers(answer)
                if ref_numbers:
                    num_cov.append(len(ref_numbers & answer_numbers) / len(ref_numbers))
                ref_stems, answer_stems = stems(ref), stems(answer)
                if ref_stems:
                    term_cov.append(len(ref_stems & answer_stems) / len(ref_stems))
        summary[tag] = {
            "n": len(rows),
            "answered": answered,
            "refused": refused,
            "error": errors,
            "p50": statistics.median(lat) if lat else 0,
            "numbers": statistics.mean(num_cov) if num_cov else 0,
            "terms": statistics.mean(term_cov) if term_cov else 0,
            "avg_len": statistics.mean(len(r.get("answer") or "") for r in rows.values()) if rows else 0,
        }

    lines = ["# Сравнение режимов генерации", ""]
    lines.append("| Режим | answered | refused | error | p50, мс | числа из эталона | термины эталона | ср. длина |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for tag, title in TAGS:
        if tag not in summary:
            lines.append(f"| {title} | — | — | — | — | — | — | — |")
            continue
        s = summary[tag]
        lines.append(
            f"| {title} | {s['answered']}/{s['n']} | {s['refused']} | {s['error']} | "
            f"{s['p50']:.0f} | {s['numbers']:.2f} | {s['terms']:.2f} | {s['avg_len']:.0f} |"
        )
    lines.append("")
    lines.append("«числа из эталона»/«термины эталона» — доля чисел и словоформ эталонного "
                 "ответа, найденных в ответе системы (авто-прокси полноты, не замена экспертной оценке).")
    lines.append("")

    (OUT_DIR / "modes_comparison.md").write_text("\n".join(lines), encoding="utf-8")

    manual = ["id,category,expected,reference_answer,"
              + ",".join(f"answer_{tag},score_{tag}" for tag, _ in TAGS)]
    for qid in ids:
        first = next(found[tag][qid] for tag, _ in TAGS if tag in found and qid in found[tag])
        cells = [qid, first.get("category") or "", first.get("expected_status") or "",
                 (first.get("reference_answer") or "").replace('"', "'")[:400]]
        for tag, _ in TAGS:
            record = found.get(tag, {}).get(qid)
            answer = (record.get("answer") or "").replace('"', "'")[:400] if record else ""
            if record and record.get("status") != "answered":
                answer = f"[{record.get('status')}] {answer}"
            cells.extend([f'"{answer}"', ""])
        manual.append(",".join(str(cell) for cell in cells))
    (OUT_DIR / "manual_scores.csv").write_text("\n".join(manual) + "\n", encoding="utf-8-sig")

    print("\n".join(lines))
    print("\nФайлы:")
    print("  out/modes_comparison.md  — сводная таблица")
    print("  out/manual_scores.csv    — для ручной оценки 0/1/2 в Excel")


if __name__ == "__main__":
    main()