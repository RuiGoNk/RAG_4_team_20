# -*- coding: utf-8 -*-
"""Прогон 30 вопросов в текущем режиме. Файл: out/eval_<EVAL_TAG>.jsonl"""
import json
import os
import pathlib
import sys
import statistics
import time

import httpx

BASE = "http://127.0.0.1:8000"
QUESTIONS = pathlib.Path("eval_questions_A.jsonl")
OUT_DIR = pathlib.Path("out")


def post_once(client, payload, retries=4):
    response = client.post(BASE + "/ask", json=payload)
    for attempt in range(retries):
        if response.status_code != 429:
            return response
        wait = 20.0
        header = response.headers.get("Retry-After")
        if header and header.replace(".", "").isdigit():
            wait = float(header)
        print(f"    429 rate limit — жду {wait:.0f} с ({attempt + 1}/{retries})")
        time.sleep(wait)
        response = client.post(BASE + "/ask", json=payload)
    return response


def _parse_args():
    """--ids QA-01,QA-05  |  --tag gigachat_big  |  --limit 10"""
    ids, tag, limit = None, None, None
    argv = sys.argv[1:]
    index = 0
    while index < len(argv):
        arg = argv[index]
        value = argv[index + 1] if index + 1 < len(argv) else None
        if arg == "--ids" and value:
            ids = {item.strip() for item in value.split(",") if item.strip()}
            index += 2
        elif arg == "--tag" and value:
            tag = value.strip()
            index += 2
        elif arg == "--limit" and value and value.isdigit():
            limit = int(value)
            index += 2
        else:
            index += 1
    if ids is None and os.getenv("EVAL_IDS"):
        ids = {item.strip() for item in os.getenv("EVAL_IDS").split(",") if item.strip()}
    if tag is None:
        tag = os.getenv("EVAL_TAG", "current").strip() or "current"
    if limit is None and os.getenv("EVAL_LIMIT"):
        try:
            limit = int(os.getenv("EVAL_LIMIT"))
        except ValueError:
            limit = None
    return ids, tag, limit


def main():
    if not QUESTIONS.exists():
        print("Нет eval_questions_A.jsonl"); raise SystemExit(1)
    ids, tag, limit = _parse_args()
    out = OUT_DIR / f"eval_{tag}.jsonl"
    rows = [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()]
    if ids:
        rows = [row for row in rows if row.get("id") in ids]
        print(f"фильтр по id: {len(rows)} вопросов {sorted(ids)}")
    if limit:
        rows = rows[:limit]
        print(f"лимит: {limit}")
    if not rows:
        print("после фильтра не осталось вопросов — проверьте --ids")
        raise SystemExit(1)
    out.parent.mkdir(parents=True, exist_ok=True)

    records, lat = [], []
    with httpx.Client(timeout=300, trust_env=False) as client:
        for row in rows:
            started = time.perf_counter()
            try:
                response = post_once(client, {
                    "question": row["question"],
                    "mode": row.get("mode") or "local_only",
                    "top_k": 5,
                })
                data = response.json() if response.text.strip() else {}
            except Exception as exc:
                data = {}
                print(f"{row['id']} сбой клиента: {type(exc).__name__}")
            elapsed = int((time.perf_counter() - started) * 1000)
            lat.append(elapsed)

            record = {
                "id": row["id"],
                "category": row.get("category"),
                "question": row["question"],
                "expected_status": row.get("expected_status"),
                "expected_doc_ids": row.get("expected_doc_ids") or [],
                "reference_answer": row.get("reference_answer"),
                "tag": tag,
                "status": data.get("status"),
                "answer": data.get("answer") or "",
                "sources": data.get("sources") or [],
                "retrieved": data.get("retrieved") or [],
                "external_source": data.get("external_source") or {"used": False, "status": "disabled"},
                "llm_mode": data.get("llm_mode"),
                "error_message": data.get("error_message"),
                "latency_ms": elapsed,
            }
            records.append(record)
            print(f"  {record['id']} | {str(record['status']):22s} | {elapsed:6d} ms")
            time.sleep(0.15)

    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n",
                   encoding="utf-8")
    modes = {}
    for record in records:
        modes[record["llm_mode"]] = modes.get(record["llm_mode"], 0) + 1
    print(f"\nтег: {tag} | записей: {len(records)}")
    print(f"p50: {statistics.median(lat):.0f} ms | max: {max(lat)} ms")
    print("llm_mode:", modes)
    print("файл:", out)


if __name__ == "__main__":
    main()
