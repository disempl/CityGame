"""Рендерит все анимации робота на одном текстовом экране.

Слой A для диагностики idle-бага: доказывает чистоту head-слоя.
Каждая строка = подпись + 11-строчное лицо, составленное ЯВНЫМ вызовом
compose(emotion, blink=..., pupil=..., y_off=...).

Запуск: python tools/render_all_animations.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.robot_head import CozmoHead, FACES, HEAD_ROWS


def render_face_with_params(head: CozmoHead, emotion: str, blink_state: str,
                            saccade_dx: int, saccade_dy: int, y_off: int) -> list[str]:
    """Явно устанавливает параметры и возвращает compose()."""
    head._emotion = emotion
    head._blink_state = blink_state
    head._saccade_dx = saccade_dx
    head._saccade_dy = saccade_dy
    head._face_y_off = y_off
    return head.compose()


def render_all_animations() -> str:
    """Собирает вертикальный список всех анимаций."""
    head = CozmoHead(deterministic=False)
    
    sections = []
    
    # 1. Базовые эмоции
    emotions = ["neutral", "thinking", "caught", "laughing", "sad", 
                "sleeping", "glitch", "offline", "poweroff"]
    
    for emo in emotions:
        if emo in ("offline", "poweroff"):
            # Эти эмоции могут не быть в FACES, пропускаем
            continue
        sections.append(f"=== EMOTION: {emo.upper()} ===")
        lines = render_face_with_params(head, emo, "open", 0, 0, 0)
        sections.extend(lines)
        sections.append("")
    
    # 2. IDLE-фазы для neutral
    sections.append("=== IDLE PHASES (neutral) ===")
    sections.append("")
    
    # Открыт (базовое состояние)
    sections.append("--- NEUTRAL: open ---")
    lines = render_face_with_params(head, "neutral", "open", 0, 0, 0)
    sections.extend(lines)
    sections.append("")
    
    # Моргание (blink)
    sections.append("--- NEUTRAL: blink (closed) ---")
    lines = render_face_with_params(head, "neutral", "closed", 0, 0, 0)
    sections.extend(lines)
    sections.append("")
    
    # Саккады
    sections.append("--- NEUTRAL: saccade-right ---")
    lines = render_face_with_params(head, "neutral", "open", 1, 0, 0)
    sections.extend(lines)
    sections.append("")
    
    sections.append("--- NEUTRAL: saccade-left ---")
    lines = render_face_with_params(head, "neutral", "open", -1, 0, 0)
    sections.extend(lines)
    sections.append("")
    
    sections.append("--- NEUTRAL: saccade-up ---")
    lines = render_face_with_params(head, "neutral", "open", 0, -1, 0)
    sections.extend(lines)
    sections.append("")
    
    sections.append("--- NEUTRAL: saccade-down ---")
    lines = render_face_with_params(head, "neutral", "open", 0, 1, 0)
    sections.extend(lines)
    sections.append("")
    
    # Дыхание (y_off)
    sections.append("--- NEUTRAL: breath-up (y_off=-1) ---")
    lines = render_face_with_params(head, "neutral", "open", 0, 0, -1)
    sections.extend(lines)
    sections.append("")
    
    sections.append("--- NEUTRAL: breath-down (y_off=1) ---")
    lines = render_face_with_params(head, "neutral", "open", 0, 0, 1)
    sections.extend(lines)
    sections.append("")
    
    return "\n".join(sections)


if __name__ == "__main__":
    output = render_all_animations()
    
    # Сохраняем в файл для отчёта (приоритет над print для избежания проблем с кодировкой)
    out_path = os.path.join(os.path.dirname(__file__), "..", "logs", "all_animations_dump.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(output)
    
    # Выводим первые 200 строк для отладки
    lines = output.split("\n")
    for line in lines[:200]:
        try:
            print(line)
        except UnicodeEncodeError:
            print(line.encode('ascii', 'replace').decode('ascii'))
    
    print(f"\n[Сохранено в {out_path}]")
