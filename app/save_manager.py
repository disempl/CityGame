import json
import os
from datetime import datetime

from .paths import get_app_dir, atomic_write_json

SAVEGAME_FILE = "savegame.json"
SAVEGAME_VERSION = 1
SAVES_DIR = "saves"

# Ключи обязательные для валидного pending_robot_answer (F-19)
_PENDING_REQUIRED_KEYS = ("display_name", "normalized_name", "is_fake")


def _is_valid_pending(pending_data) -> bool:
    """True если pending_robot_answer — словарь с обязательными ключами.

    Битый/чужой pending не должен ронять загрузку (F-19): тогда
    контроллер получит pending=None и начнёт ответ заново.
    """
    if not isinstance(pending_data, dict):
        return False
    return all(key in pending_data for key in _PENDING_REQUIRED_KEYS)

class SaveManager:
    def __init__(self, save_file: str | None = None):
        # Путь от каталога данных, а не от «рабочей папки» ярлыка (F-09)
        self.save_file = save_file or os.path.join(get_app_dir(), SAVEGAME_FILE)
    
    def has_savegame(self):
        return os.path.exists(self.save_file)
    
    def has_valid_savegame(self):
        """Проверяет, что savegame существует И turn >= 1 (после первого хода)."""
        if not self.has_savegame():
            return False
        data = self.load()
        if data is None:
            return False
        # turn >= 1 означает, что было хотя бы одно действие
        return data.get("turn", 0) >= 1
    
    def load(self):
        if not self.has_savegame():
            return None
        try:
            with open(self.save_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            # savegame.json вида [1,2] — не словарь: AttributeError исключён (F-19)
            if not isinstance(data, dict):
                return None
            if data.get("version") != SAVEGAME_VERSION:
                return None
            return data
        except (json.JSONDecodeError, IOError, UnicodeDecodeError):
            # KeyError здесь недостижим (весь доступ через .get) —
            # убран как мёртвый переизбыток (review-0002 finding 8)
            return None
    
    def save(self, controller):
        # Получаем состояние: для реального Controller используем _game.state,
        # для mock-контроллеров — controller.state напрямую
        if hasattr(controller, '_game'):
            state = controller._game.state
            game = controller._game
        else:
            state = controller.state
            game = controller.game if hasattr(controller, 'game') else controller
        
        stats = getattr(controller, 'stats', {})
        
        # Сохраняем pending_robot_answer если есть (для восстановления после загрузки)
        pending_answer = None
        if hasattr(game, 'pending_robot_answer') and game.pending_robot_answer is not None:
            pa = game.pending_robot_answer
            pending_answer = {
                "display_name": pa.display_name,
                "normalized_name": pa.normalized_name,
                "is_fake": pa.is_fake,
                "resolved": pa.resolved,
            }
        
        data = {
            "version": SAVEGAME_VERSION,
            "level": state.level,
            "turn": state.moves_used,
            "inspector_lives": state.player_lives,
            "robot_lives": state.robot_lives,
            "hints_remaining": state.hints_remaining,
            "hints_per_level": state.level,
            "required_letter": getattr(state, 'required_letter', None),
            "used_cities": list(game.used_names),
            "last_player_city": getattr(state, 'last_player_city', ''),
            "last_robot_answer": getattr(state, 'last_robot_answer', ''),
            "robot_status": getattr(state, 'robot_status', 'idle'),
            "pending_robot_answer": pending_answer,
            "stats": {
                "robots_exposed": stats.get("robots_exposed", 0),
                "false_accusations": stats.get("false_accusations", 0),
                "hints_used": stats.get("hints_used", 0),
                "levels_cleared": stats.get("levels_cleared", 0),
            },
            "log": getattr(controller, '_log_rows', [])[-20:],
        }
        # Атомарная запись: temp + os.replace (F-09) — обрезанный
        # savegame.json больше не возможен при выключении в момент хода.
        atomic_write_json(self.save_file, data)
    
    def delete(self):
        if self.has_savegame():
            os.remove(self.save_file)
    
    def load_into_controller(self, controller):
        data = self.load()
        if data is None:
            return False
        
        # Для реального Controller используем _game.state напрямую
        # (controller.state возвращает snapshot/deepcopy, изменения в который теряются)
        # Для mock-контроллеров — controller.state напрямую
        if hasattr(controller, '_game'):
            state = controller._game.state
            controller._game.used_names = set(data.get("used_cities", []))
            game = controller._game
        else:
            state = controller.state
            if hasattr(controller, 'game'):
                controller.game.used_names = set(data.get("used_cities", []))
                game = controller.game
            else:
                game = controller
        
        state.level = data.get("level", 1)
        state.moves_used = data.get("turn", 0)
        state.player_lives = data.get("inspector_lives", 3)
        state.robot_lives = data.get("robot_lives", 1)
        state.hints_remaining = data.get("hints_remaining", 1)
        if hasattr(state, 'required_letter'):
            state.required_letter = data.get("required_letter", None)
        if hasattr(state, 'last_player_city'):
            state.last_player_city = data.get("last_player_city", "")
        if hasattr(state, 'last_robot_answer'):
            state.last_robot_answer = data.get("last_robot_answer", "")
        if hasattr(state, 'robot_status'):
            state.robot_status = data.get("robot_status", "idle")
        
        # Восстанавливаем current_level_config (критично для should_lie)
        if hasattr(game, 'current_level_config'):
            from core.levels import LevelConfig
            game.current_level_config = LevelConfig(data.get("level", 1))
        
        # Восстанавливаем pending_robot_answer если есть
        if hasattr(game, 'pending_robot_answer'):
            pending_data = data.get("pending_robot_answer")
            if _is_valid_pending(pending_data):
                from core.robot import RobotAnswer
                game.pending_robot_answer = RobotAnswer(
                    display_name=pending_data["display_name"],
                    normalized_name=pending_data["normalized_name"],
                    is_fake=pending_data["is_fake"],
                    resolved=pending_data.get("resolved", False),
                )
            else:
                game.pending_robot_answer = None
        
        # Обновляем статистику в контроллере
        if hasattr(controller, 'stats'):
            stats = data.get("stats", {})
            controller.stats["robots_exposed"] = stats.get("robots_exposed", 0)
            controller.stats["false_accusations"] = stats.get("false_accusations", 0)
            controller.stats["hints_used"] = stats.get("hints_used", 0)
            controller.stats["levels_cleared"] = stats.get("levels_cleared", 0)
            
        if hasattr(controller, '_log_rows') and data.get("log"):
            controller._log_rows = data["log"]
        
        # Восстанавливаем _log_counter из длины лога
        if hasattr(controller, '_log_counter') and data.get("log"):
            controller._log_counter = len(data["log"])
            
        return True

    # ------------------------------------------------------------------ #
    # Архив слотов (saves/)
    # ------------------------------------------------------------------ #

    def _get_saves_dir(self) -> str:
        """Возвращает путь к директории saves/ относительно save_file."""
        base_dir = os.path.dirname(os.path.abspath(self.save_file))
        saves_dir = os.path.join(base_dir, SAVES_DIR)
        return saves_dir

    def _ensure_saves_dir(self) -> str:
        """Создаёт директорию saves/ если её нет."""
        saves_dir = self._get_saves_dir()
        os.makedirs(saves_dir, exist_ok=True)
        return saves_dir

    def _next_slot_number(self, saves_dir: str) -> int:
        """Возвращает следующий свободный номер слота."""
        existing = self.list_slots()
        if not existing:
            return 1
        max_num = max(s.get("slot_number", 0) for s in existing)
        return max_num + 1

    def save_slot(self, controller) -> str:
        """Сохраняет текущую игру в слот archives/saves/slot_NN.json."""
        saves_dir = self._ensure_saves_dir()
        slot_num = self._next_slot_number(saves_dir)
        
        # Получаем данные из save() метода
        if hasattr(controller, '_game'):
            state = controller._game.state
            game = controller._game
        else:
            state = controller.state
            game = controller.game if hasattr(controller, 'game') else controller
        
        stats = getattr(controller, 'stats', {})
        
        # Сохраняем pending_robot_answer если есть (для восстановления после загрузки)
        pending_answer = None
        if hasattr(game, 'pending_robot_answer') and game.pending_robot_answer is not None:
            pa = game.pending_robot_answer
            pending_answer = {
                "display_name": pa.display_name,
                "normalized_name": pa.normalized_name,
                "is_fake": pa.is_fake,
                "resolved": pa.resolved,
            }
        
        data = {
            "version": SAVEGAME_VERSION,
            "level": state.level,
            "turn": state.moves_used,
            "inspector_lives": state.player_lives,
            "robot_lives": state.robot_lives,
            "hints_remaining": state.hints_remaining,
            "hints_per_level": state.level,
            "required_letter": getattr(state, 'required_letter', None),
            "used_cities": list(game.used_names),
            "last_player_city": getattr(state, 'last_player_city', ''),
            "last_robot_answer": getattr(state, 'last_robot_answer', ''),
            "robot_status": getattr(state, 'robot_status', 'idle'),
            "pending_robot_answer": pending_answer,
            "stats": {
                "robots_exposed": stats.get("robots_exposed", 0),
                "false_accusations": stats.get("false_accusations", 0),
                "hints_used": stats.get("hints_used", 0),
                "levels_cleared": stats.get("levels_cleared", 0),
            },
            "log": getattr(controller, '_log_rows', [])[-20:],
            "saved_at": datetime.now().isoformat(),
            "case_no": slot_num,
        }
        
        slot_file = os.path.join(saves_dir, f"slot_{slot_num:02d}.json")
        # Атомарная запись: temp + os.replace (F-09)
        atomic_write_json(slot_file, data)
        return slot_file

    def list_slots(self) -> list[dict]:
        """Возвращает список слотов, отсортированный по saved_at."""
        saves_dir = self._get_saves_dir()
        if not os.path.isdir(saves_dir):
            return []
        
        slots = []
        for fname in os.listdir(saves_dir):
            if not fname.endswith(".json"):
                continue
            fpath = os.path.join(saves_dir, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # Битый слот (не словарь) — пропускаем, а не падаем (F-19)
                if not isinstance(data, dict):
                    continue
                mtime = os.path.getmtime(fpath)
                slots.append({
                    "file": fpath,
                    "filename": fname,
                    "data": data,
                    "mtime": mtime,
                    "saved_at": data.get("saved_at", ""),
                    "level": data.get("level", 0),
                    "turn": data.get("turn", 0),
                    "case_no": data.get("case_no", 0),
                    "slot_number": int(fname.replace("slot_", "").replace(".json", "")),
                })
            except (json.JSONDecodeError, IOError, ValueError):
                continue
        
        # Сортировка по времени модификации (новые первые)
        slots.sort(key=lambda s: s["mtime"], reverse=True)
        return slots

    def load_slot(self, slot_path: str, controller) -> bool:
        """Загружает слот из архива в контроллер.

        F-19: проверяет version и структуру — битый слот или слот
        другой версии не загружается молча, контроллер показывает
        явное сообщение (см. Controller.journal_load_selected).
        """
        try:
            with open(slot_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError, UnicodeDecodeError):
            return False

        if not isinstance(data, dict):
            return False
        if data.get("version") != SAVEGAME_VERSION:
            return False
        
        if hasattr(controller, '_game'):
            state = controller._game.state
            controller._game.used_names = set(data.get("used_cities", []))
            game = controller._game
        else:
            state = controller.state
            if hasattr(controller, 'game'):
                controller.game.used_names = set(data.get("used_cities", []))
                game = controller.game
            else:
                game = controller
        
        state.level = data.get("level", 1)
        state.moves_used = data.get("turn", 0)
        state.player_lives = data.get("inspector_lives", 3)
        state.robot_lives = data.get("robot_lives", 1)
        state.hints_remaining = data.get("hints_remaining", 1)
        if hasattr(state, 'required_letter'):
            state.required_letter = data.get("required_letter", None)
        if hasattr(state, 'last_player_city'):
            state.last_player_city = data.get("last_player_city", "")
        if hasattr(state, 'last_robot_answer'):
            state.last_robot_answer = data.get("last_robot_answer", "")
        if hasattr(state, 'robot_status'):
            state.robot_status = data.get("robot_status", "idle")
        
        # Восстанавливаем current_level_config (критично для should_lie)
        if hasattr(game, 'current_level_config'):
            from core.levels import LevelConfig
            game.current_level_config = LevelConfig(data.get("level", 1))
        
        # Восстанавливаем pending_robot_answer если есть
        if hasattr(game, 'pending_robot_answer'):
            pending_data = data.get("pending_robot_answer")
            if _is_valid_pending(pending_data):
                from core.robot import RobotAnswer
                game.pending_robot_answer = RobotAnswer(
                    display_name=pending_data["display_name"],
                    normalized_name=pending_data["normalized_name"],
                    is_fake=pending_data["is_fake"],
                    resolved=pending_data.get("resolved", False),
                )
            else:
                game.pending_robot_answer = None
        
        if hasattr(controller, 'stats'):
            stats = data.get("stats", {})
            controller.stats["robots_exposed"] = stats.get("robots_exposed", 0)
            controller.stats["false_accusations"] = stats.get("false_accusations", 0)
            controller.stats["hints_used"] = stats.get("hints_used", 0)
            controller.stats["levels_cleared"] = stats.get("levels_cleared", 0)
        
        # log — только список; мусор («log": "мусор») не попадает в
        # _log_rows и не падает при рендере журнала (review-0002
        # finding 4)
        log_rows = data.get("log")
        if isinstance(log_rows, list):
            if hasattr(controller, '_log_rows'):
                controller._log_rows = log_rows
            if hasattr(controller, '_log_counter'):
                controller._log_counter = len(log_rows)
        
        return True

    def delete_slot(self, slot_path: str) -> bool:
        """Удаляет слот из архива."""
        try:
            if os.path.exists(slot_path):
                os.remove(slot_path)
                return True
        except IOError:
            pass
        return False