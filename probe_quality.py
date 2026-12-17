# -*- coding: utf-8 -*-
"""Сырое качество GigaChat: 4 варианта промпта на 3 вопросах. Без verify_answer."""
import json
import os
import time

import httpx

import task3.agent as A

A._load_dotenv()

BASE = os.getenv("LLM_BASE_URL", "").rstrip("/")
KEY = os.getenv("LLM_API_KEY", "")
MODEL = os.getenv("LLM_MODEL", "GigaChat-4-708B-A41B")
VERIFY = os.getenv("LLM_VERIFY_TLS", "true").strip().lower() not in {"0", "false", "no"}
headers = {"Authorization": f"Bearer {KEY}"}

EXCERPT = (
    "10.21. Работник обязан уведомить Работодателя о своём увольнении "
    "не позднее чем за 14 дней до даты предполагаемого увольнения, "
    "направив заявление в Кадровую службу через систему кадрового ЭДО."
)
QUESTION = ("За сколько дней работник обязан предупредить работодателя "
            "об увольнении по собственному желанию?")

VARIANTS = [
    ("A: короткий, без JSON", 200,
     [{"role": "system", "content": "Отвечай кратко по-русски, только по тексту выдержки."},
      {"role": "user", "content": f"Выдержка:\n{EXCERPT}\n\nВопрос: {QUESTION}"}],
     None),
    ("B: JSON-инструкция, схема OFF", 400,
     [{"role": "system", "content": 'Ответь только JSON: {"answer": "краткий факт по выдержке"}. Без пояснений.'},
      {"role": "user", "content": f"Выдержка:\n{EXCERPT}\n\nВопрос: {QUESTION}"}],
     None),
    ("C: JSON + json_schema", 400,
     [{"role": "system", "content": "Верни ответ строго по схеме."},
      {"role": "user", "content": f"Выдержка:\n{EXCERPT}\n\nВопрос: {QUESTION}"}],
     {"type": "json_schema", "json_schema": {
         "name": "answer", "strict": True,
         "schema": {"type": "object",
                    "properties": {"answer": {"type": "string"}},
                    "required": ["answer"]}}}),
    ("D: как в проекте (claims)", 288,
     [{"role": "system", "content": A.SYSTEM_PROMPT.replace("{example_id}", "L1")},
      {"role": "user", "content": json.dumps(
          {"question": QUESTION,
           "documents": {"1": "Правила внутреннего трудового распорядка"},
           "evidence": [{"id": "L1", "document": 1, "text": EXCERPT}]},
          ensure_ascii=False)}],
     None),
]

with httpx.Client(timeout=120, trust_env=False, verify=VERIFY) as client:
    for name, limit, messages, schema in VARIANTS:
        payload = {"model": MODEL, "messages": messages,
                   "temperature": 0, "max_completion_tokens": limit}
        if schema:
            payload["response_format"] = schema
        started = time.perf_counter()
        try:
            response = client.post(f"{BASE}/chat/completions", headers=headers, json=payload)
            elapsed = time.perf_counter() - started
            print("=" * 78)
            print(f"{name} | HTTP {response.status_code} | {elapsed:.2f} с")
            if response.status_code == 200:
                body = response.json()
                choice = (body.get("choices") or [{}])[0]
                content = choice.get("message", {}).get("content", "") or ""
                usage = body.get("usage") or {}
                print(f"  finish: {choice.get('finish_reason')} | "
                      f"completion: {usage.get('completion_tokens')}")
                print(f"  Ответ: {content[:400]}")
                has_number = any(n in content for n in ("14", "две недел", "14-ти"))
                print(f"  Есть верный факт (14 дней): {'ДА' if has_number else 'НЕТ'}")
            else:
                print("  тело:", response.text[:250])
        except Exception as exc:
            print(f"{name} | ОШИБКА {type(exc).__name__}: {exc}")
        time.sleep(3.0)   # лимит 25/60 с
