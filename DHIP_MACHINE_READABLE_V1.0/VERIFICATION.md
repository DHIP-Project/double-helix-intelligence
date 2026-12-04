# DHIP v1.0 — проверка комплекта

Дата подготовки: 2026-12-04. Авторский псевдоним: DHIP_Project.

## Окружение

- Python: 3.12.14 (Windows).
- jsonschema: 4.26.0.
- Зависимости проверены командой pip check; конфликтов не найдено.

## Выполнено

1. Строгое чтение JSON и проверка JSON Schema Draft 2020-12.
2. Protocol, Benchmark и Dataset прошли схему и семантические проверки.
3. 29 автоматических тестов: успешны; полный вывод в TEST_RESULTS.txt.
4. Проверены вычисления всех 10 метрик, ожидаемые E_H=10, разница B03=12,
   E_A=8; context_only исключён из устойчивого улучшения ИИ.
5. Проверены отрицательные сценарии: безопасность, индивидуальная автономия,
   снижение самостоятельных результатов, неизвестные проверки, пропуски,
   пустые группы, отсутствие контроля, несопоставимые модели, невалидированная
   и неавторизованная обратная связь, недопустимые типы и числа, дубли,
   неизвестные поля, изменение контрактов и обязательных условий.
6. Сохранён пример отчёта с SHA-256 входных файлов; без абсолютных путей.
7. При сборке проверяются синтаксис всех JSON и приватные локальные пути,
   формируется SHA256.txt; ZIP проверяется на целостность, распаковывается
   и проверяется по всем суммам, после чего повторяются валидация и 29 тестов.

## Контрольные команды

```text
python DHIP_EVALUATOR.py --validate-only
python -m unittest -v test_dhip.py
python DHIP_EVALUATOR.py --output evaluation_report.json
```

Результат проверки структуры:

```text
VALID: schema, protocol, benchmark, dataset, and semantic checks.
```

## Границы проверки

Все записи и обзоры синтетические. Модели и люди в эксперименте не участвовали.
Тесты подтверждают работу прототипа на этих примерах и ошибочных входах; они
не подтверждают научную валидность DHIP, безопасность реального применения,
эффективность инструкции на моделях, статистическую значимость или причинную связь.
Классы 0–4 не назначены, коэволюция не доказана, общего рейтинга нет.
GitHub не подключался; публикация не выполнялась.

## Public privacy and coverage patch

- Rechecked on Python 3.13.5 with jsonschema 4.26.0. The original environment above is historical.
- Removed internal conversation references and renamed provenance notes to PUBLIC_PROVENANCE.md.
- Added a minimum data-coverage gate and three regression tests; strengthened the missing-control test.
- All 32 tests passed; synthetic example regenerated. No change to scientific conclusions or the v1.0 input schema.
- This is a local patch; repository state and history cleanup are separate.
