import json
import sys

from paths import DIALOGS_DIR
from .formatting import parse_formatting


class DialogueManager:
    """
    Загружает диалоги из JSON и управляет активным диалогом.

    Каждая реплика в JSON может быть строкой или одноэлементным списком;
    нормализация выполняется один раз при загрузке.
    """

    def __init__(self, level_name, flags, box=None, level=None):
        self.level_name = level_name
        self.flags = flags
        self.box = box
        self.level = level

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
            (
                clean,
                color_map,
                pause_map,
                forced_reply,
                next_map,
                func_map,
            ) = parse_formatting(raw)
            self.box.show(
                clean,
                color_map,
                pause_map,
                forced_reply,
                next_map,
                func_map,
            )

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

        (
            clean_text,
            format_map,
            pause_map,
            forced_reply,
            next_map,
            func_map,
        ) = parse_formatting(raw_text)
        self.box.show(
            clean_text,
            format_map,
            pause_map,
            forced_reply,
            next_map,
            func_map,
        )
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

    def update(self, delta_time):
        """
        Вызывается из on_update уровня каждый кадр, пока диалог активен.
        Обрабатывает [func=...] и [next].
        """
        if not self.active or self.box is None:
            return

        if self.box.pending_func_calls:
            for call_str in self.box.pending_func_calls:
                self._invoke_func(call_str)
            self.box.clear_pending_func_calls()

        if self.box.next_requested:
            self.box.consume_next_request()
            self.advance()

    # ------------------------------------------------------------------ [func=...]

    def _invoke_func(self, call_str):
        """
        call_str: '_spawn_monster(Zombie())', '_spawn_monster()' или 'foo'.
        Выполняет соответствующую функцию уровня с переданными аргументами.
        """
        if self.level is None:
            print(f"[WARN] [func={call_str}] — уровень не передан в менеджер")
            return

        name, _, args_part = call_str.partition("(")
        name = name.strip()
        args_part = args_part.rstrip(")").strip()

        func = getattr(self.level, name, None)
        if func is None or not callable(func):
            print(f"[WARN] [func={call_str}] — функция '{name}' не найдена в уровне")
            return

        try:
            if args_part:
                args = eval(
                    f"({args_part},)",
                    self._eval_namespace(),
                )
                func(*args)
            else:
                func()
        except Exception as e:
            print(f"[ERROR] [func={call_str}]: {e}")

    def _eval_namespace(self):
        """Пространство имён модуля уровня для eval аргументов [func=...]."""
        ns = {}
        try:
            mod_name = type(self.level).__module__
            module = sys.modules.get(mod_name)
            if module is not None:
                ns.update(vars(module))
        except Exception:
            pass
        return ns