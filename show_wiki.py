# -*- coding: utf-8 -*-
import pathlib
import re

path = pathlib.Path("task3/agent.py")
lines = path.read_text(encoding="utf-8").splitlines()

print("=== строки с WikiLookup / yaml / ExternalConfig ===")
for i, line in enumerate(lines, 1):
    if re.search(r"WikiLookup|yaml|ExternalConfig|role1_config|expand", line):
        print(f"{i:4d}: {line.rstrip()[:150]}")

print("\n=== класс WikiLookup целиком ===")
start = next((i for i, l in enumerate(lines) if l.startswith("class WikiLookup")), None)
if start is None:
    print("не найден — пришлите вывод первого блока")
else:
    for j in range(start, min(start + 60, len(lines))):
        print(f"{j+1}: {lines[j]}")