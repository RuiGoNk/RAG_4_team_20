# -*- coding: utf-8 -*-
"""Проверка переносимости: индексация другого корпуса без правки кода."""
import json
import pathlib
import shutil
import sys
import time

import httpx

BASE = "http://127.0.0.1:8000"
SOURCE = pathlib.Path("Dataset_A/documents")
for guess in (SOURCE, pathlib.Path("task1/Dataset_A/documents"), pathlib.Path("dataset_a/documents")):
    if guess.exists():
        SOURCE = guess
        break
SUBSET = pathlib.Path("out/_subset_corpus")
LIMIT = 10


def call_index(client, data_dir):
    started = time.perf_counter()
    response = client.post(BASE + "/index", json={"data_dir": str(data_dir)})
    seconds = round(time.perf_counter() - started, 2)
    body = response.text[:400]
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    return response.status_code, seconds, payload, body


def health(client):
    return client.get(BASE + "/health").json()


def main():
    if not SOURCE.exists():
        print("Не нашёл Dataset_A/documents. Укажите путь в переменной SOURCE.")
        sys.exit(1)

    docs = sorted(SOURCE.glob("*.docx"))[:LIMIT]
    print(f"исходный корпус: {SOURCE} | документов в подвыборке: {len(docs)}")

    with httpx.Client(timeout=600, trust_env=False) as client:
        before = health(client)
        print("до смены: documents_indexed =", before.get("documents_indexed"))

        if SUBSET.exists():
            shutil.rmtree(SUBSET)
        SUBSET.mkdir(parents=True, exist_ok=True)
        for doc in docs:
            shutil.copy2(doc, SUBSET / doc.name)

        code, seconds, payload, body = call_index(client, SUBSET)
        print(f"\nPOST /index (подвыборка) → HTTP {code} за {seconds} с")
        print("ответ:", json.dumps(payload, ensure_ascii=False)[:300] or body)
        after = health(client)
        print("после смены: documents_indexed =", after.get("documents_indexed"))
        ok_subset = code == 200 and after.get("documents_indexed") == len(docs)
        print(("PASS  " if ok_subset else "FAIL  ") + f"indexed == {len(docs)} без правки кода")

        code2, seconds2, payload2, _ = call_index(client, SOURCE)
        print(f"\nPOST /index (исходный корпус) → HTTP {code2} за {seconds2} с")
        print("ответ:", json.dumps(payload2, ensure_ascii=False)[:300])
        restored = health(client)
        print("восстановлено: documents_indexed =", restored.get("documents_indexed"))
        ok_restore = code2 == 200 and (restored.get("documents_indexed") or 0) > len(docs)
        print(("PASS  " if ok_restore else "FAIL  ") + "исходный корпус восстановлен")

        if ok_restore:
            probe = client.post(BASE + "/ask", json={
                "question": "за сколько дней заявление об увольнении",
                "mode": "local_only", "top_k": 5}).json()
            print("\nконтрольный вопрос:", probe.get("status"),
                  [s.get("doc_id") for s in probe.get("sources", [])])

    print("\nИТОГ:", "ПРОЙДЕНО" if (ok_subset and ok_restore) else "ПРОВАЛЕНО")
    sys.exit(0 if (ok_subset and ok_restore) else 1)

if __name__ == "__main__":
    main()