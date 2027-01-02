import re

import arcade
from .ui.text import PixelText
from paths import font


class DevConsole:
    """
    Глобальная консоль разработчика (синглтон).

    Состояние (dev_mode, show_grid, player_speed_mul) хранится в единственном
    экземпляре и переживает смену уровней. Команды регистрируются через
    register(); обработчик получает строку аргументов. Рисуется в экранных
    координатах через default_camera.

    Команды say и player_color не регистрируются здесь — их реализуют
    уровни, которым эти команды доступны.
    """

    _instance = None

    OPEN_KEYS = (arcade.key.GRAVE,)

    LOG_COLORS = {
        "white": arcade.color.WHITE,
        "gray": arcade.color.LIGHT_GRAY,
        "red": arcade.color.RED,
        "green": arcade.color.GREEN,
        "yellow": arcade.color.YELLOW,
        "orange": arcade.color.ORANGE,
        "cyan": arcade.color.CYAN,
        "magenta": arcade.color.MAGENTA,
        "blue": arcade.color.CORNFLOWER_BLUE,
        "dark_red": arcade.color.DARK_RED,
    }
    DEFAULT_LOG_COLOR = arcade.color.LIGHT_GRAY

    _TAG_RE = re.compile(r"\[(\w+|\/)\]")

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(
        self, font_path=font("MorsiPix.ttf"), font_family="MorsiPix", font_size=16
    ):
        if self._initialized:
            return
        self._initialized = True

        self.pixel_text = PixelText(font_path, font_family, font_size)
        self.font_size = font_size

        self.active = False
        self.buffer = ""
        self._cursor_blink = 0.0
        self._cursor_visible = True

        self._pending = None

        self.dev_mode = False
        self.show_grid = False
        self.player_speed_mul = 1.0

        self._commands = {}
        self._register_builtin()

        self.log_lines = []
        self.max_log_lines = 8

    def _register_builtin(self):
        self.register("ifeelpowers", self._cmd_ifeelpowers)
        self.register("grid", self._cmd_grid)
        self.register("player_speed", self._cmd_player_speed)
        self.register("clear", self._cmd_clear)

    def _cmd_ifeelpowers(self, args=""):
        """
        Переключает dev-режим. Включение требует подтверждения, потому что
        помечает сохранение как «читерское».
        """
        if args.strip().lower() in ("?", "help"):
            self.log("usage: ifeelpowers", color="green")
            self.log("turns on/off the dev mode", color="yellow")
            return

        if self.dev_mode:
            self.dev_mode = False
            self.log("dev_mode = False", color="green")
            return

        def _enable():
            self.dev_mode = True
            self.log("dev_mode = True", color="green")

        self.confirm(
            "[red]Are you sure?[/] Save will be marked as a [yellow]cheater file[/]!",
            _enable,
        )

    def _cmd_clear(self, args=""):
        if args.strip().lower() in ("?", "help"):
            self.log("usage: clear", color="green")
            self.log("clears the console output", color="yellow")
            return
        self.log_lines.clear()

    def _cmd_grid(self, args=""):
        if args.strip().lower() in ("?", "help"):
            self.log("usage: grid", color="green")
            self.log("turns on/off the world grid", color="yellow")
            return
        self.show_grid = not self.show_grid
        self.log(f"show_grid = {self.show_grid}", color="green")

    def _cmd_player_speed(self, args=""):
        if args.strip().lower() in ("?", "help"):
            self.log("usage: player_speed <number>", color="green")
            self.log("adds a speed multiplier to the player", color="yellow")
            return
        try:
            value = float(args) if args.strip() else 1.0
        except ValueError:
            self.log("usage: player_speed <number>", color="green")
            self.log("adds a speed multiplier to the player", color="yellow")
            return
        if self.dev_mode:
            self.player_speed_mul = value
            self.log(f"player_speed_mul = {self.player_speed_mul}", color="green")
        else:
            self.log("dev mode required", color="red")
            

    def register(self, name: str, fn):
        self._commands[name.lower()] = fn

    def _parse_colored(self, text, base_color):
        """
        Разбирает инлайн-теги вида '[red]текст[/]' и превращает строку в
        список сегментов [(text, color), ...]. Вложенность поддерживается
        через стек цветов; неизвестные теги игнорируются.
        """
        segments = []
        stack = [base_color]
        pos = 0
        for m in self._TAG_RE.finditer(text):
            if m.start() > pos:
                segments.append((text[pos : m.start()], stack[-1]))
            tag = m.group(1).lower()
            if tag == "/":
                if len(stack) > 1:
                    stack.pop()
            else:
                stack.append(self.LOG_COLORS.get(tag, stack[-1]))
            pos = m.end()
        if pos < len(text):
            segments.append((text[pos:], stack[-1]))
        return segments or [("", base_color)]

    @staticmethod
    def parse_choice_args(args):
        """
        Разбирает аргументы команды choice.
        Синтаксис:  choice <вариант1>; <вариант2>
        Возвращает список строк (минимум 2) или None, если аргументов мало.
        """
        parts = [p.strip() for p in args.split(";")]
        parts = [p for p in parts if p]
        if len(parts) < 2:
            return None
        return parts[:2]

    def log(self, message: str, color=None):
        """
        Добавляет строку в вывод консоли.

        color может быть именем из LOG_COLORS, RGB-кортежем или None
        (тогда используется цвет по умолчанию). Внутри строки поддерживаются
        инлайн-теги вроде '[red]...[/]'.
        """
        if color is None:
            color = self.DEFAULT_LOG_COLOR
        elif isinstance(color, str):
            color = self.LOG_COLORS.get(color.lower(), self.DEFAULT_LOG_COLOR)

        segments = self._parse_colored(str(message), color)
        self.log_lines.append(segments)
        if len(self.log_lines) > self.max_log_lines:
            self.log_lines = self.log_lines[-self.max_log_lines :]

    def confirm(self, prompt: str, callback):
        """Запрашивает подтверждение yes/no; callback() вызывается при 'y'/'yes'."""
        self._pending = (callback, prompt)
        self.log(prompt + " [y/n]")

    def toggle(self):
        self.active = not self.active
        if self.active:
            self.buffer = ""
            self._cursor_blink = 0.0
            self._cursor_visible = True

    def close(self):
        self.active = False
        self.buffer = ""
        self._pending = None

    def reset(self):
        """Полный сброс состояния — для «New Game» и подобных сценариев."""
        self.active = False
        self.buffer = ""
        self._cursor_blink = 0.0
        self._cursor_visible = True
        self._pending = None

        self.dev_mode = False
        self.show_grid = False
        self.player_speed_mul = 1.0

        self.log_lines.clear()

    def on_key_press(self, key, modifiers):
        if not self.active:
            return False

        if key == arcade.key.ESCAPE:
            if self._pending is not None:
                self._pending = None
                self.log("cancelled", color="orange")
                return True
            self.close()
            return True

        if key in (arcade.key.ENTER, arcade.key.RETURN):
            self._submit()
            return True

        if key == arcade.key.BACKSPACE:
            self.buffer = self.buffer[:-1]
            return True

        return False

    def on_text(self, text):
        if not self.active:
            return
        for ch in text:
            if ch.isprintable():
                self.buffer += ch

    def _submit(self):
        cmd = self.buffer.strip()
        self.buffer = ""
        if not cmd:
            return

        if self._pending is not None:
            self.log("> " + cmd)
            answer = cmd.lower()
            callback, _ = self._pending
            self._pending = None

            if answer in ("y", "yes", "да"):
                try:
                    callback()
                except Exception as e:
                    self.log(f"error: {e}", color="red")
            elif answer in ("n", "no", "нет"):
                self.log("cancelled", color="orange")
            else:
                self.log("expected yes/no, cancelled", color="red")
            return

        self.log("> " + cmd)

        name, _, args = cmd.partition(" ")
        fn = self._commands.get(name.lower())
        if fn:
            try:
                fn(args)
            except Exception as e:
                self.log(f"error: {e}", color="red")
        else:
            self.log(f"unknown command: {name}", color="red")

    def update(self, delta_time):
        if not self.active:
            return
        self._cursor_blink += delta_time
        if self._cursor_blink >= 0.5:
            self._cursor_blink -= 0.5
            self._cursor_visible = not self._cursor_visible

    def draw(self, window):
        """
        Рисует подложку, строку ввода с курсором и историю вывода.

        Строка ввода идёт сверху, история — ниже и в обратном порядке
        (свежие сообщения ближе к вводу). Цветные сегменты внутри одной
        строки склеиваются по горизонтали через PixelText.text_width.
        """
        if not self.active:
            return

        x = 8
        line_height = self.font_size + 2

        total_lines = len(self.log_lines) + 1
        panel_height = total_lines * line_height + 16
        arcade.draw_lbwh_rectangle_filled(
            0,
            window.height - panel_height,
            window.width,
            panel_height,
            (0, 0, 0, 160),
        )

        prompt = "> " + self.buffer
        if self._cursor_visible:
            prompt += "_"

        input_text = self.pixel_text.make(
            prompt,
            x,
            window.height - 8,
            scale=1,
            color=arcade.color.WHITE,
            anchor_x="left",
            anchor_y="top",
        )
        input_text.draw()

        y = window.height - 8 - line_height
        for segments in reversed(self.log_lines):
            cur_x = x
            for seg_text, seg_color in segments:
                if not seg_text:
                    continue
                text = self.pixel_text.make(
                    seg_text,
                    cur_x,
                    y,
                    scale=1,
                    color=seg_color,
                    anchor_x="left",
                    anchor_y="top",
                )
                text.draw()
                cur_x += self.pixel_text.text_width(text)
            y -= line_height


def get_console():
    return DevConsole()
