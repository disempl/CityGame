# Города против робота

Ретро-терминальная игра про инспектора бюро топонимической проверки, который ловит робота-архивариуса на вымышленных городах.

**Версия:** v1.0.4

---

## Лор

Год 2087. НПО «РЕГИСТР» обнаружило аномалию в архиве топонимов. Робот-архивариус ТИ-47 начал выдавать несуществующие города. Вы — инспектор бюро топонимической проверки, ваша задача — выявить дефект.

Каждый уровень — это смена. Вы называете город на заданную букву, робот отвечает своим городом. Среди его ответов могут быть вымышленные топонимы — ваша задача вовремя распознать ложь и предъявить обвинение. Но будьте осторожны: ложное обвинение стоит жизни.

С каждой сменой ТИ-47 адаптируется: меняет стратегию лжи, учится скрывать вымысел за правдоподобными ответами, начинает задавать вопросы. 10 уровней, 10 смен, один финальный протокол.

---

## Особенности

- **Ретро CRT/TUI-интерфейс** — моноширинный шрифт, сканлайны, виньетка, мерцание (CRTEffects, app/effects.py)
- **Двухколоночный layout** — TTY-сетка для терминального вида (app/tty_grid.py, app/renderer.py)
- **ASCII-голова робота с 11 эмоциями** — neutral, thinking, caught, laughing, sleeping, glitch, smug, happy, surprised, sad, wink (app/robot_head.py)
- **Idle/live-анимации** — моргание, саккады, левитация (app/robot_head.py)
- **Города России real/fake** — словари data/cities_ru.txt и data/fakes_ru.txt (core/database.py, core/robot.py)
- **Подсказки** — ограниченное количество на каждый уровень (core/hints.py, app/controller.py)
- **Обвинения** — клавиша 1 для разоблачения робота (app/controller.py)
- **10 уровней** — нарастающая сложность, вероятность лжи растёт (core/levels.py)
- **3 жизни инспектора / жизни робота** — потеря жизни при ложном обвинении (core/game.py)
- **Ложь робота** — адаптивная вероятность, зависящая от уровня и хода (core/robot.py, core/levels.py)
- **Сохранения** — savegame.json и архив слотов saves/ (app/save_manager.py)
- **Журнал смен** — загрузка и удаление сохранённых слотов из меню (app/controller.py)
- **Настройки** — CRT вкл/выкл, громкость, скорость печати (app/settings.py)
- **Звуковое сопровождение** — WAV/MP3 из assets/sounds/, процедурные SFX через numpy (app/sound_manager.py)
- **Фоновая музыка** — Terminal Pulse (меню), Static Loop (игра), ambient hum/static (app/sound_manager.py)
- **Boot sequence** — анимация загрузки терминала ТИ-47 с возможностью skip (app/__main__.py, app/controller.py)
- **GitHub Actions CI** — pytest + render_proof на windows-latest (.github/workflows/ci.yml)
- **Golden dumps** — эталонные снимки рендера для регрессионных тестов (tests/golden_dumps/)
- **Render proof** — headless-доказательство рендера: 197 проверок через surfarray (tools/render_proof.py)

---

## Скриншоты

<!-- TODO: скриншоты будут добавлены после создания tools/export_readme_screenshots.py -->

Скриншоты будут добавлены после создания tools/export_readme_screenshots.py. Сейчас в репозитории отсутствуют готовые изображения для README.

---

## Управление

| Клавиша | Действие |
|---------|----------|
| `Enter` | Подтвердить выбор / пропустить typewriter / перейти к следующему уровню |
| `Esc` | Выход в меню (с подтверждением) / выход из настроек |
| `Tab` | Использовать подсказку (в фазе PLAYER_INPUT) |
| `1` | Предъявить обвинение роботу (в фазе PLAYER_INPUT) |
| `↑` / `↓` | Навигация по меню / журналу смен |
| `←` / `→` | Изменение значений в настройках |
| `Backspace` | Удалить символ в поле ввода |
| `Delete` | Удалить выбранный слот в журнале смен |
| `F2` | Переключить CRT-эффекты вкл/выкл |
| Ввод текста | Название города (кириллица, через TEXTINPUT) |
| `Enter` (boot) | Стадия 1: пропустить typewriter; Стадия 2: перейти в меню |

*Источник: app/__main__.py (обработка KEYDOWN), app/controller.py (handle_hotkey).*

---

## Запуск из исходников

**Требования:**
- Python 3.11
- pygame==2.6.1
- numpy==2.4.6

**Установка и запуск:**

```powershell
python -m pip install -r requirements.txt
python -m app
```

Файл `run_game.py` существует как entry point для будущей сборки .exe. Dev-запуск остаётся `python -m app`.

---

## Тесты

```powershell
python -m pytest tests/ -v
python tools/render_proof.py
```

- **tests/** — 647+ тестов через pytest (unit + golden dumps + render proof)
- **tools/render_proof.py** — headless-доказательство рендера: проходит через 13 фаз, сохраняет PNG-снимки, выполняет 197 проверок

---

## Сборка .exe

Сборка Windows-версии выполняется скриптом `build.ps1`.

Скрипт использует PyInstaller в режиме one-dir (без `--onefile`) и console-режиме (без `--windowed`), собирая исполняемый файл:

```text
dist\CityGame\CityGame.exe
```

Временные файлы сборки и `.spec`-файл помещаются в каталог `build/`. Каталоги `build/` и `dist/` игнорируются Git (см. `.gitignore`) и не должны попадать в репозиторий.

Сборка включает ресурсы:
- `data/`
- `assets/`

и использует иконку `assets/icon.ico`. Точка входа для exe: `run_game.py`.

После успешной сборки скрипт проверяет наличие `dist\CityGame\CityGame.exe` и выполняет короткий smoke-запуск с переменными окружения `SDL_VIDEODRIVER=dummy` и `SDL_AUDIODRIVER=dummy`.

Запуск сборки из корня репозитория:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
```

При необходимости можно явно указать интерпретатор Python:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 -PythonExe ".venv\Scripts\python.exe"
```

---

## Структура проекта

```text
app/                    # pygame-слой: контроллер, рендер, CRT, звуки, сохранения, настройки, версия
core/                   # игровая логика без pygame: города, уровни, робот, подсказки, состояние
data/                   # словари городов (cities_ru.txt, fakes_ru.txt), шрифт (font.ttf)
assets/                 # иконка (icon.ico), звуки (sounds/*.wav, sounds/*.mp3)
tools/                  # dev-утилиты: render_proof, генерация дампов, headless-проверки
tests/                  # pytest + golden dumps (tests/golden_dumps/)
docs/                   # служебная документация разработки (BACKLOG_COSMETIC.md)
.github/workflows/      # CI: pytest + render_proof (ci.yml)
requirements.txt        # runtime-зависимости (pygame, pytest, numpy)
requirements-build.txt  # зависимости сборки exe (pyinstaller)
run_game.py             # entry point для PyInstaller
build.ps1               # сборка Windows one-dir exe через PyInstaller
.gitignore
README.md
```

---

## CI

GitHub Actions (`.github/workflows/ci.yml`):

- **Платформа:** windows-latest
- **Python:** 3.11
- **Шаг 1 — pytest:** `python -m pytest tests/ -v` с `SDL_VIDEODRIVER=dummy` и `SDL_AUDIODRIVER=dummy`
- **Шаг 2 — render_proof:** `python tools/render_proof.py` с теми же SDL-переменными
- **Артефакты:** upload pytest-report.txt + render-proof-report.txt + logs/ как `ci-logs` (if-no-files-found: warn)
- **Зависимости:** pinned в requirements.txt

---

## Лицензия

```
License: TBD
```
