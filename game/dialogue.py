import json
import sys

from paths import DIALOGS_DIR
from .formatting import parse_formatting


class DialogueManager:
    """
    Загружает диалоги из JSON и управляет активным диалогом.

    Формат chunk — плоский список строк. Каждая строка — либо реплика
    (с разметкой [color=...], [next], [func=...] и т.п.), либо
    управляющий тег:

        "[choice=Да|Нет]"  — выбор из двух вариантов
        "[result=0]"       — начало ветки для варианта 0
        "[result=1]"       — начало ветки для варианта 1

    При загрузке старый формат (списки-обёртки, ["choice", A, B])
    нормализуется к плоским строкам.
    """

    CHOICE_PREFIX = "[choice="
    RESULT_PREFIX = "[result="

    def __init__(self, level_name, flags, box=None, level=None, choice_box=None):
        self.level_name = level_name
        self.flags = flags
        self.box = box
        self.choice_box = choice_box
        self.level = level

        self.data = {}
        self.active = False
        self.lines = []
        self.index = 0

        # состояние выбора
        self._choice_active = False
        self._choice_options = []
        self._choice_result = None
        self._choice_branches = {}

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

    @classmethod
    def _normalize(cls, data):
        """
        Приводит каждый набор реплик к плоскому списку строк.

        Правила для элемента chunk:
          "строка"                  -> "строка"
          ["строка"]                -> "строка"
          ["choice", A, B]          -> "[choice=A|B]"
          ["[result=N]"]            -> "[result=N]"
          [A, B, ...] (прочее)      -> " ".join(...)   (на всякий случай)
        """
        result = {}
        for key, entry in data.items():
            normalized = []
            for chunk in entry.get("dialogues") or []:
                if isinstance(chunk, str):
                    chunk = [chunk]

                flat = []
                for c in chunk:
                    if isinstance(c, (list, tuple)):
                        if c and c[0] == "choice":
                            opts = "|".join(str(x) for x in c[1:3])
                            flat.append(f"[choice={opts}]")
                        elif len(c) == 1:
                            flat.append(c[0])
                        else:
                            flat.append(" ".join(str(x) for x in c))
                    else:
                        flat.append(c)
                normalized.append(flat)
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

    # ------------------------------------------------------------------ choice

    @property
    def choice_active(self):
        return self._choice_active

    @property
    def choice_box(self):
        return self._choice_box

    @choice_box.setter
    def choice_box(self, value):
        self._choice_box = value

    @property
    def choice_result(self):
        """Индекс выбранного варианта после on_choice_made(); иначе None."""
        return self._choice_result

    def on_choice_made(self, index):
        """
        index: 0 — первый вариант, 1 — второй.
        Продолжает диалог по ветке [result=index], если она есть;
        иначе закрывает диалог.
        """
        self._choice_result = index
        self._choice_active = False
        if self._choice_box is not None:
            self._choice_box.hide()
        self._choice_options = []

        branch = self._choice_branches.get(index)
        self._choice_branches = {}

        if not branch:
            self.active = False
            self.lines = []
            self.index = 0
            self._hide_box()
            return

        self.lines = list(branch)
        self.index = 0
        self.active = True
        if self.lines:
            self._show_current()
        else:
            self.active = False
            self._hide_box()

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
        self._choice_active = False
        self._choice_branches = {}

        # если choice стоит в самом начале — сразу переключаемся
        first = self.lines[0]
        if isinstance(first, str) and first.strip().startswith(self.CHOICE_PREFIX):
            options, branches = self._parse_choice_block(self.lines, 0)
            if options is not None:
                self._choice_active = True
                self._choice_options = options
                self._choice_result = None
                self._choice_branches = branches
                self._hide_box()
                if self._choice_box is not None:
                    self._choice_box.show(options)
                return True

        self._show_current()
        return True

    def _find_choice(self, chunk):
        for i, line in enumerate(chunk):
            if isinstance(line, str) and line.strip().startswith(self.CHOICE_PREFIX):
                return i
        return None

    @classmethod
    def _parse_choice_tag(cls, line):
        """'[choice=Да|Нет]' -> ['Да', 'Нет'] или None."""
        tag = line.strip()
        inner = tag[len(cls.CHOICE_PREFIX):-1]
        parts = inner.split("|")
        if len(parts) < 2:
            print(f"[WARN] [choice=...] требует 2 варианта: {line!r}")
            return None
        return [parts[0].strip(), parts[1].strip()]

    @classmethod
    def _parse_choice_block(cls, chunk, choice_idx):
        """
        Возвращает (options, branches) или (None, None).
        branches: {index: [реплики]} — строки после [result=N]
        до следующего [result=M] или конца chunk.
        """
        options = cls._parse_choice_tag(chunk[choice_idx])
        if options is None:
            return None, None

        branches = {}
        current = None
        for line in chunk[choice_idx + 1:]:
            if isinstance(line, str) and line.strip().startswith(cls.RESULT_PREFIX):
                tag = line.strip()
                try:
                    current = int(tag[len(cls.RESULT_PREFIX):-1])
                except ValueError:
                    print(f"[WARN] плохой тег ветки: {tag!r}")
                    current = None
                if current is not None:
                    branches.setdefault(current, [])
                continue
            if current is not None:
                branches[current].append(line)
        return options, branches

    def _start_with_choice(self, chunk, choice_idx):
        options, branches = self._parse_choice_block(chunk, choice_idx)
        if options is None:
            return False

        prompt_text = " ".join(
            parse_formatting(p)[0]
            for p in chunk[:choice_idx]
            if isinstance(p, str)
        )

        self.lines = list(chunk)
        self.index = choice_idx
        self._choice_branches = branches
        self.active = True
        self._choice_active = True
        self._choice_options = options
        self._choice_result = None

        self._hide_box()
        if self._choice_box is not None:
            self._choice_box.show(options, prompt_text)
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
        self._choice_active = False
        self._choice_branches = {}
        return True

    def start_choice(self, options):
        if self.active:
            return False
        if len(options) < 2:
            print(f"[WARN] start_choice: нужно 2 варианта, получено {len(options)}")
            return False

        self.lines = []
        self.index = 0
        self.active = True
        self._choice_active = True
        self._choice_options = list(options[:2])
        self._choice_result = None
        self._choice_branches = {}

        self._hide_box()
        if self._choice_box is not None:
            self._choice_box.show(self._choice_options)
        return True

    def advance(self):
        if not self.active:
            return
        if self._choice_active:
            return
        self.index += 1
        if self.index >= len(self.lines):
            self.active = False
            self.lines = []
            self.index = 0
            self._hide_box()
            return

        line = self.lines[self.index]
        if isinstance(line, str) and line.strip().startswith(self.CHOICE_PREFIX):
            # наткнулись на choice посреди сценария
            options, branches = self._parse_choice_block(self.lines, self.index)
            if options is not None:
                self._choice_active = True
                self._choice_options = options
                self._choice_result = None
                self._choice_branches = branches
                self._hide_box()
                if self._choice_box is not None:
                    self._choice_box.show(options)
                return

        self._show_current()

    def update(self, delta_time):
        """
        Вызывается из on_update уровня каждый кадр, пока диалог активен.
        Обрабатывает [func=...] и [next].
        """
        if self._choice_active:
            return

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