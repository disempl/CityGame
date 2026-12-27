# Задача: 0002c — Сохранения, настройки, сборка (F-08, F-09, F-10, F-19)

- **статус:** done (принято автором 2026-12-27)
- **создана:** 2026-12-26
- **приоритет:** высокий
- **ADR:** нет
- **эпик:** `0002-bugfixes`

## Цель (S)

Исправить находки `reports/audit-v1.md` в слоях сохранения/настроек/сборки:
F-08 (fullscreen), F-09 (пути от exe + атомарная запись), F-10 (fail-fast
пустой БД + `sys._MEIPASS`), F-19 (версия и устойчивость load_slot).

## Критерии приёмки (M)

- F-08: переключение fullscreen работает и применяется при старте;
  ручной прогон автором (чёрный/застывший экран исключён).
- F-09: пути сохранений от папки exe (frozen-aware); запись temp+rename;
  тест на атомарность (обрубок не появляется).
- F-10: пустая/отсутствующая база реальных городов — явная ошибка, а не
  тихая деградация; пути учитывают PyInstaller (`sys._MEIPASS`);
  smoke-тест build проверяет загрузку БД.
- F-19: `load_slot` проверяет version; повреждённый слот → явное сообщение
  без падения; тест на битый слот.
- pytest и render_proof позеленели; сборка `build.ps1` проходит.

## Размер и бюджет (A/T)

- 3–4 файла, 1 сессия; ручной прогон exe — на авторе.
- Лимит 2 попытки на фикс.

## Затронутые файлы

- `app/save_manager.py`, `app/settings.py`, `core/database.py`, `build.ps1`,
  тесты.

## Контекст и ссылки

- Реестр: `reports/audit-v1.md`; SPEC.md §3 (сохранения), открытые вопросы
  совместимости 1.0↔2.0 — зафиксировать решение при правке F-09/F-19.

## Отчёт

> Заполняет исполнитель после завершения.

- **Сделано:** все 4 находки батча, коммит `5fae8f0` (ветка
  `task/0002-bugfixes`, worktree `0002-bugfixes`).

  | ID | Что сделано | Где |
  |----|-------------|-----|
  | F-08 | Fullscreen применяется через `display_callback`: `__main__` пересоздаёт режим окна из `Theme.WIDTH/HEIGHT` и обновляет surface рендерера новым методом `Renderer.set_screen()`; сохранённый `fullscreen: true` применяется при старте; голый `except: pass` и хардкод (1280, 720) убраны (fallback `_apply_fullscreen_pygame` — с обработкой ошибки) | `app/settings.py`, `app/__main__.py`, `app/renderer.py` |
  | F-09 | Новый `app/paths.py`: `get_app_dir()` — frozen: каталог exe, dev: каталог проекта (parent app/); `atomic_write_json()` — temp-файл + `os.replace` (атомарен на одной томе). Все точки записи (`SaveManager.save`, `save_slot`, `SettingsManager.save`) переведены на атомарную запись; дефолтные пути savegame/settings — от каталога данных | `app/paths.py`, `app/save_manager.py`, `app/settings.py` |
  | F-10 | `core/database.py`: базовый путь data/ учитывает `sys._MEIPASS` (PyInstaller 6 onefile/onedir); `CityDatabase` хранит `cities_path`/`fakes_path`; fail-fast пустой БД в `__main__` — явная ошибка с путями файлов и `sys.exit(1)`; smoke `build.ps1` ловит такой ранний выход (проверено: сборка с data/ проходит smoke) | `core/database.py`, `app/__main__.py` |
  | F-19 | `load()`/`load_slot()`/`list_slots()` проверяют `isinstance(data, dict)` (savegame вида `[1,2]` больше не даёт AttributeError) и `version`; `load_into_controller` устойчив к отсутствующим ключам (`.get` с дефолтами); `pending_robot_answer` валидируется `_is_valid_pending` (битый → None, без KeyError); контроллер показывает явное сообщение: «СОХРАНЕНИЕ ПОВРЕЖДЕНО…» (load_game) и «СЛОТ ПОВРЕЖДЁН ИЛИ НЕСОВМЕСТИМОЙ ВЕРСИИ…» (journal_load_selected); `last_error` рисуется на всех фазах, включая JOURNAL | `app/save_manager.py`, `app/controller.py` |

  Попутно: SPEC.md §5 закрыт открытый вопрос совместимости сейвов
  1.0↔2.0 (формат не менялся, `SAVEGAME_VERSION = 1` — сейвы 1.0.4
  загружаются 2.0; строгая проверка version отсекает чужие/битые файлы).
  MAP.md: добавлена строка про `app/paths.py`.

- **Проверено (команды и результат):**
  - `pytest tests/` — **690 passed** (было 674, +16 регрессий
    TestF08/F09/F10/F19 в `tests/test_audit_regressions.py`), 0 failed
  - `tools/render_proof.py` — **PASS 197/197**
  - `tools/autoplay.py --seeds 5` — все прогоны чисты
  - `build.ps1 -PythonExe <venv>` — **BUILD_OK + SMOKE_OK, exit 0**
    (exe 4.76 МБ; smoke 5 с с dummy-драйверами — fail-fast пустой БД
    пойман бы как ранний выход)
  - Ручные пункты — **проверяю вручную (автор)**: F-08 «настройки →
    FULLSCREEN ВКЛ; перезапуск с fullscreen=true» и F-09 «ярлык с другой
    рабочей папкой» — в чек-листе `reports/audit-v1.md`.

- **Осталось / замечания:**
  - F-08/F-09 в живой exe-сессии проверяет автор (пункты чек-листа);
    кодовая часть закрыта тестами.
  - Открытых вопросов к автору по этому батчу нет.