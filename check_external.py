# -*- coding: utf-8 -*-
"""Проверка внешнего адаптера и деградации при его недоступности."""
import json
import sys
import time

import httpx

BASE = "http://127.0.0.1:8000"
EXPECT_DEGRADED = "--degraded" in sys.argv

CASES = [
    ("QA-28", "В инструкции по настройке PhonerLite указан предпочтительный транспортный протокол TCP. "
              "Как расшифровывается TCP и чем он принципиально отличается от UDP?"),
    ("QA-29", "Для удалённого доступа используется OpenVPN. Что представляет собой технология OpenVPN, "
              "по какой лицензии она распространяется и какую криптографическую библиотеку использует?"),
    ("QA-30", "Регламент работы с обращениями по ПДн ссылается на Федеральный закон № 152-ФЗ "
              "«О персональных данных». Когда был принят этот закон и с какой даты он вступил в силу?"),
]

def main():
    mode = "local_plus_external"
    print("режим:", mode, "| ожидание:", "ДЕГРАДАЦИЯ" if EXPECT_DEGRADED else "живой источник")
    results = []
    with httpx.Client(timeout=120, trust_env=False) as client:
        for qid, question in CASES:
            started = time.perf_counter()
            response = client.post(BASE + "/ask",
                                   json={"question": question, "mode": mode, "top_k": 5})
            ms = int((time.perf_counter() - started) * 1000)
            if response.status_code != 200 or not response.text.strip():
                print(f"{qid} | HTTP {response.status_code} | тело пустое")
                results.append({"id": qid, "http": response.status_code, "ok": False})
                continue
            data = response.json()
            ext = data.get("external_source") or {}
            print("=" * 74)
            print(f"{qid} | {data.get('status')} | {ms} ms | "
                  f"external={{used:{ext.get('used')}, status:{ext.get('status')}}}")
            print("  sources:", [s.get("source_type") for s in data.get("sources", [])])
            print("  answer:", (data.get("answer") or "")[:220])
            results.append({
                "id": qid, "http": response.status_code, "status": data.get("status"),
                "external_status": ext.get("status"), "external_used": ext.get("used"),
                "source_types": [s.get("source_type") for s in data.get("sources", [])],
                "latency_ms": ms, "ok": True,
            })

    print("\n" + "=" * 74)
    checks = []
    for item in results:
        if not item.get("ok"):
            checks.append((item["id"], "HTTP-ответ получен", False))
            continue
        checks.append((item["id"], "HTTP 200", item["http"] == 200))
        checks.append((item["id"], "status не error", item["status"] != "error"))
        if EXPECT_DEGRADED:
            checks.append((item["id"], "external_status != ok",
                           item["external_status"] not in ("ok", None)))
            checks.append((item["id"], "внешний не использован", item["external_used"] is False))
            checks.append((item["id"], "локальная часть не потеряна",
                           item["status"] in ("answered", "insufficient_evidence")))
        else:
            checks.append((item["id"], "external_status == ok", item["external_status"] == "ok"))
            checks.append((item["id"], "внешний источник задействован",
                           item["external_used"] is True or "external" in item["source_types"]))
    failed = 0
    for qid, name, ok in checks:
        print(("PASS  " if ok else "FAIL  ") + f"{qid} · {name}")
        failed += int(not ok)
    print("\nИТОГ:", "ПРОЙДЕНО" if not failed else f"ПРОВАЛЕНО ({failed})")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()