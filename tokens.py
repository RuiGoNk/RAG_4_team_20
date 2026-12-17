# -*- coding: utf-8 -*-
import json
import pathlib
import statistics

files = sorted(pathlib.Path("log").glob("*.jsonl"),
               key=lambda p: p.stat().st_mtime, reverse=True)
path = files[0]
print("Файл:", path.name)

rows = []
for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
    if not line.strip():
        continue
    try:
        rec = json.loads(line)
    except ValueError:
        continue
    if rec.get("event") == "ready":
        print("ready:", "external_enabled =", rec.get("external_enabled"),
              "| documents =", rec.get("documents_indexed"),
              "| chunks =", rec.get("chunks_indexed"))
    if rec.get("event") == "ask":
        rows.append(rec)

print()
speeds = []
for rec in rows:
    timings = rec.get("timings_ms") or {}
    gen_ms = timings.get("generation")
    tokens = rec.get("model_tokens") or {}
    completion = tokens.get("completion_tokens")
    prompt = tokens.get("prompt_tokens")
    print(f"{str(rec.get('question'))[:42]:44s} | {rec.get('status'):22s} | {rec.get('answer_method')}")
    if gen_ms is not None:
        line = f"    generation={gen_ms} ms | prompt={prompt} | completion={completion}"
        if completion and gen_ms:
            speed = completion / (gen_ms / 1000)
            speeds.append(speed)
            line += f" | {speed:.1f} ток/с"
        print(line)

if speeds:
    print(f"\nскорость: медиана {statistics.median(speeds):.1f} ток/с | "
          f"min {min(speeds):.1f} | max {max(speeds):.1f}")
    for limit in (96, 288):
        print(f"  {limit} токенов займут ≈ {limit / statistics.median(speeds):.0f} с")
else:
    print("\nНет записей с completion_tokens — модель не вернула usage")