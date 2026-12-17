# Как работать с этим проектом

Это полный проект «Кейс 4. RAG-поиск и ответы по базе знаний» с добавленной частью 3 (слой ответа: отбор фрагментов, проверка ограничений).

## 1. Распаковать
Распакуйте архив в папку без пробелов и кириллицы в пути, например `C:\projects\rag_case4\`. Внутри должны быть папки `task1`, `task2`, `task3`, `task4`.

## 2. Открыть в PyCharm
`File → Open` → выбрать папку `rag_case4` → **Open in New Window**.
Затем `Settings → Project: rag_case4 → Python Interpreter → Add Interpreter → Virtualenv Environment → New`, base interpreter Python 3.12 или новее → OK.

## 3. Установить зависимости
В терминале PyCharm (он уже в нужной папке и с нужным venv):
```
pip install -r requirements.txt
pip install pytest httpx
```

## 4. Переменные окружения
В PowerShell (действуют до закрытия окна):
```powershell
$env:RAG_CACHE_DIR = "C:\rag_cache"
New-Item -ItemType Directory -Force C:\rag_cache | Out-Null
```
`RAG_SELECT` — переключатель моей логики отбора:
```powershell
$env:RAG_SELECT = "1"    # новая логика
$env:RAG_SELECT = "0"    # исходное поведение проекта
```
В PyCharm удобнее задать оба в `Run → Edit Configurations → Environment variables`.

## 5. Запустить сервис
```
python -m task4.launch
```
Первый запуск скачает движок модели и веса (~1.2 ГБ) в `RAG_CACHE_DIR` — это несколько минут. Далее сервис на `http://127.0.0.1:8000`.

Проверка:
```powershell
Invoke-RestMethod http://127.0.0.1:8000/health | ConvertTo-Json
```
Ожидается `status: ok`, `index_ready: true`, `documents_indexed: 88`.

Вопрос:
```powershell
$body = @{ question = "за сколько дней заявление об увольнении"; mode = "local_only"; top_k = 5 } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8000/ask -Method Post -Body ([Text.Encoding]::UTF8.GetBytes($body)) -ContentType "application/json" | ConvertTo-Json -Depth 6
```
Если русский текст выглядит как кракозябры — выполните `chcp 65001` и повторите, или запустите `python ask.py` (см. п.7).

Swagger на `/docs` в этой версии отключён (`docs_url=None`) — это известное ограничение, интерфейс доступен на `http://127.0.0.1:8000/`.

## 6. Тесты моей части
```
python -m pytest task3/tests_part3_constraints.py -q
```
Ожидается: `8 passed`. Если падает — файл `constraints.py` не на месте.

## 7. Быстрый прогон вопросов
```
python ask.py
```
(если файла нет — создайте по образцу из документации части 3, он опрашивает `/ask` по 5–6 вопросам и печатает статус, ответ, источники и время).

## 8. Замер метрик отбора
```
python scripts_dev/stage1_eval.py
```
Печатает: `retrieval_doc_hit@5`, `select_doc_hit`, `select_empty_rate_on_answerable`, `refusal_correct`, `full_coverage`. Опорные значения на 30 вопросах: 0.96 / 0.80 / 0.00 / 0.60 / 0.88.

## 9. Что нельзя менять
- `task1/`, `task2/` — чужие части, правки не наши.
- Контракт ответа `POST /ask` (`status`, `answer`, `sources`, `retrieved`, `external_source`) — его проверяет приёмка.
- Промпты и пороги фиксируются до freeze; после freeze правки запрещены.

## 10. Если что-то не работает
| Симптом | Причина | Что делать |
|---|---|---|
| `KeyError: 'RAG_CACHE_DIR'` | переменная не задана | п.4, PowerShell: `$env:...` (не `set`) |
| `404` на `/docs` | так и задумано в этой версии | использовать `/` или запросы из п.5 |
| `/ask` → `503 llm_unavailable` | модель не стартовала | смотреть `log\*.jsonl`, повторить запуск |
| `200` на `/health`, но `/ask` пустой | не переиндексирован корпус | `POST /index` |
| Тесты не находятся | запуск не из корня проекта | `cd` в папку с `task1..task4` |
