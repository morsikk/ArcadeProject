import json

from paths import DIALOGS_DIR
from .formatting import parse_formatting


class DialogueManager:
    """
    Загружает диалоги из JSON и управляет активным диалогом.

    Каждая реплика в JSON может быть строкой или одноэлементным списком;
    нормализация выполняется один раз при загрузке.
    """

    def __init__(self, level_name, flags, box=None):
        self.level_name = level_name
        self.flags = flags
        self.box = box

        self.data = {}
        self.active = False
        self.lines = []
        self.index = 0

        self._load()

    # ------------------------------------------------------------------ loading

    def _load(self):
        path = DIALOGS_DIR / f"{self.level_name}.json"
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except FileNotFoundError:
            print(f"[WARN] Файл диалогов не найден: {path}")
            raw = {}
        except json.JSONDecodeError as e:
            print(f"[ERROR] Ошибка парсинга {path}: {e}")
            raw = {}

        self.data = self._normalize(raw)

    @staticmethod
    def _normalize(data):
        """Приводит каждый набор реплик к виду «список строк»."""
        result = {}
        for key, entry in data.items():
            normalized = []
            for chunk in entry.get("dialogues") or []:
                if isinstance(chunk, str):
                    chunk = [chunk]
                chunk = [
                    c[0] if isinstance(c, (list, tuple)) and len(c) == 1 else c
                    for c in chunk
                ]
                normalized.append(chunk)
            result[key] = {"dialogues": normalized}
        return result

    # ------------------------------------------------------------------ state

    def dialog_index_for(self, dialogue_path):
        """Выбор набора реплик. Точка расширения для ветвления по флагам."""
        return 0

    def on_dialogue_started(self, dialogue_path):
        """Хук для наследников: вызывается перед показом первой реплики."""
        pass

    def _show_current(self):
        if self.box and self.active and self.lines:
            raw = self.lines[self.index]
            clean, color_map, pause_map, forced_reply = parse_formatting(raw)
            self.box.show(clean, color_map, pause_map, forced_reply)

    def _hide_box(self):
        if self.box:
            self.box.hide()

    # ------------------------------------------------------------------ public

    def start(self, dialogue_path):
        entry = self.data.get(dialogue_path)
        if not entry:
            print(f"[WARN] Нет диалога '{dialogue_path}'")
            return False

        dialogues = entry.get("dialogues") or []
        idx = self.dialog_index_for(dialogue_path)
        if idx < 0 or idx >= len(dialogues):
            print(f"[WARN] Нет набора реплик #{idx} для '{dialogue_path}'")
            return False

        chunk = dialogues[idx]
        if not chunk:
            print(f"[WARN] Пустой набор реплик #{idx} для '{dialogue_path}'")
            return False

        self.lines = list(chunk)
        self.on_dialogue_started(dialogue_path)
        self.index = 0
        self.active = True
        self._show_current()
        return True

    def start_str(self, raw_text):
        """Показывает одну реплику напрямую, минуя JSON."""
        if self.active:
            return False
        if not raw_text:
            print("[WARN] Пустая реплика для start_str")
            return False

        clean_text, format_map, pause_map, forced_reply = parse_formatting(raw_text)
        self.box.show(clean_text, format_map, pause_map, forced_reply)
        self.active = True
        return True

    def advance(self):
        if not self.active:
            return
        self.index += 1
        if self.index >= len(self.lines):
            self.active = False
            self.lines = []
            self.index = 0
            self._hide_box()
        else:
            self._show_current()