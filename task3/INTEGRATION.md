# Интеграция `task3/select.py` в `task3/agent.py`

Контракт API не меняется: `AskResponse` (`agent.py:96-102`) отдаёт те же `status`, `answer`, `sources`,
`retrieved`, `external_source`, `error_message`. Правится только тело `quote_evidence`.

## 1. Импорт

Рядом с `from task2.search import ...` (`agent.py:20-22`) добавить строку:

```python
from task3.select import select_answer
```

## 2. Прокинуть `question` в `quote_evidence`

`quote_evidence` вопроса не получает, а `select_answer(question, hits, max_sentences=3)` — получает.
`build_evidence` уже принимает `question` (`agent.py:287-290`), поэтому правятся две точки вызова:

- `agent.py:338` → `return quote_evidence(evidence, weights, named, question) if quotes else evidence`
- `agent.py:356` → новая сигнатура:
  `def quote_evidence(evidence: dict[str, Retrieved], weights: dict[str, float], named: str | None, question: str) -> dict[str, Retrieved]:`

## 3. Новое тело `quote_evidence` (`agent.py:356-379`, строки 357-379 заменяются)

```python
    hits = [{"doc_id": item.doc_id, "text": item.excerpt, "rank": item.rank, "score": item.score}
            for item in evidence.values()]
    result = select_answer(question, hits, max_sentences=3)
    if not result.ok:
        return {}
    picked = {}
    for number, sentence in enumerate(result.sentences, 1):
        source = next((item for item in evidence.values() if item.doc_id == sentence.doc_id), None)
        if source is None:
            continue
        prefix = "E" if source.source_type == "external" else "L"
        picked[f"{prefix}{number}"] = source.model_copy(update={"excerpt": sentence.text})
    return picked
```

Маппинг: `Sentence.doc_id` → `Retrieved.doc_id`; `Sentence.text` → `Retrieved.excerpt` (именно это
поле `verify_quotes`, `agent.py:423-436`, кладёт в `Source.excerpt`, а `complete`, `agent.py:443-463`,
— в `passages[].text`). `Retrieved`/`Source` (`doc_id`, `title`, `excerpt`, `source_type`, `url`,
`chunk`) пересобираются из уже имеющегося объекта через `model_copy`, новых полей не вводится.
Лейблы `L1..Ln`/`E1..En` — те же, что перечисляет `QuoteSelection.ids` (`agent.py:212-214`).

## 4. Fallback: `select_answer(...).ok is False`

`return {}` — это существующий путь `insufficient_evidence`: пустой `evidence` ловится в `Agent.ask`
(`agent.py:513`) веткой `if not evidence: return` (`agent.py:535-536`). `run()` выходит, `code` остаётся
`None`, и наружу уходит `AskResponse(status="insufficient_evidence", answer=REFUSAL)` (`agent.py:519`)
с `sources=[]`, `error_message=None`, уже заполненным `retrieved` (`agent.py:524`) и прежним
`external_source`. Новых кодов ошибок и `error_message` не появляется.

## 5. Флаг `RAG_SELECT` (откат без правок кода)

`os` уже импортирован (`agent.py:8`). Старое тело `357-379` переносится в
`def _quote_evidence_legacy(evidence, weights, named)` без изменений, а в начало `quote_evidence`:

```python
    if os.getenv("RAG_SELECT", "1").strip() == "0":
        return _quote_evidence_legacy(evidence, weights, named)
```

`RAG_SELECT=0` в окружении `start.cmd` возвращает прежнее поведение; по умолчанию `"1"` — новый селектор.

Оговорка: `quotes` включается только для вопросов под `VALUE_QUESTION` (`agent.py:517`, шаблон на
`agent.py:224`), т.е. селектор влияет на «сколько/срок/размер/режим…» вопросы (Q1 и Q4 живого набора),
остальные идут прежним путём генерации — это не регресс, а граница применимости.

## 6. Как проверить

1. `python -m task3.select` → печатает `self-test OK`.
2. Перезапустить сервис (`start.cmd`) с `RAG_SELECT=1`.
3. Задать 6 живых вопросов из `LIVE` в `scripts_dev/stage1_eval.py`.
4. Ожидать: Q1 «за сколько дней заявление об увольнении» → `status=answered`,
   `sources[0].doc_id == "A-HR-009"`, в `answer` присутствует `14 дней`;
   Q6 «какие отчеты есть в битриксе» → `status=insufficient_evidence`, `answer=REFUSAL`, `sources=[]`.
5. Откат: `RAG_SELECT=0` + перезапуск — поведение как до правки.
