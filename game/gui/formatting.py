import arcade

COLORS = {
    "red": arcade.color.RED,
    "green": arcade.color.GREEN,
    "blue": arcade.color.BLUE,
    "yellow": arcade.color.YELLOW,
    "orange": arcade.color.ORANGE,
    "purple": arcade.color.PURPLE,
    "white": arcade.color.WHITE,
    "black": arcade.color.BLACK,
    "gray": arcade.color.GRAY,
    "cyan": arcade.color.CYAN,
    "pink": arcade.color.PINK,
    "brown": arcade.color.BROWN,
    "r": arcade.color.RED,
    "g": arcade.color.GREEN,
    "b": arcade.color.BLUE,
    "y": arcade.color.YELLOW,
    "w": arcade.color.WHITE,
    "k": arcade.color.BLACK,
}

DEFAULT_COLOR = arcade.color.WHITE
ESCAPE_CHAR = "|"

STYLE_FLAGS = {"bold", "italic"}
CLOSABLE_TAGS = {"color", "bold", "italic"}


def resolve_color(value):
    v = value.strip().lower()
    if v in COLORS:
        return COLORS[v]
    if v.startswith("#"):
        v = v[1:]
    if len(v) == 6:
        try:
            r = int(v[0:2], 16)
            g = int(v[2:4], 16)
            b = int(v[4:6], 16)
            return (r, g, b, 255)
        except ValueError:
            return None
    return None


class Style:
    """Набор атрибутов оформления, применяемый к одному символу текста."""

    __slots__ = ("color", "bold", "italic")

    def __init__(self, color=DEFAULT_COLOR, bold=False, italic=False):
        self.color = color
        self.bold = bold
        self.italic = italic

    def copy(self):
        return Style(self.color, self.bold, self.italic)

    def is_default(self):
        return self.color == DEFAULT_COLOR and not self.bold and not self.italic

    def __eq__(self, other):
        return (
            isinstance(other, Style)
            and self.color == other.color
            and self.bold == other.bold
            and self.italic == other.italic
        )

    def __hash__(self):
        return hash((self.color, self.bold, self.italic))


def _apply_tag_args(style: Style, args: list[str]):
    """
    Применяет аргументы тега к стилю на месте.
    Пример: ["color:red", "bold", "italic"].
    Возвращает True, если хотя бы одно поле изменилось.
    """
    changed = False
    for arg in args:
        arg = arg.strip()
        if not arg:
            continue

        if ":" in arg:
            key, _, value = arg.partition(":")
            key = key.strip().lower()
            value = value.strip()
            if key == "color":
                c = resolve_color(value)
                if c is not None and c != style.color:
                    style.color = c
                    changed = True
            continue

        low = arg.lower()
        if low == "bold":
            if not style.bold:
                style.bold = True
                changed = True
        elif low == "italic":
            if not style.italic:
                style.italic = True
                changed = True
    return changed


def _reset_style_arg(style: Style, name: str):
    """Сбрасывает одно поле стиля по имени (используется в тегах вида [/color])."""
    name = name.strip().lower()
    if name == "color":
        style.color = DEFAULT_COLOR
        return True
    if name == "bold":
        style.bold = False
        return True
    if name == "italic":
        style.italic = False
        return True
    return False


def parse_formatting(text):
    """
    Разбирает размеченный текст и возвращает (clean_text, format_map).

    format_map содержит только символы, чей стиль отличается от дефолтного.

    Поддерживаются два синтаксиса:
      - теги в квадратных скобках: [color:red;bold]...[/], [/color], [/bold], [/italic]
      - устаревший escape-формат через '|': |c-red|, |r|, '||' для литерала '|'

    Вложенные теги работают через стек состояний: [/] возвращает к предыдущему
    состоянию, [/color] сбрасывает только цвет и обновляет вершину стека.
    """
    clean = []
    format_map = {}
    cur = Style()
    stack = [cur.copy()]
    i = 0
    n = len(text)

    def _emit(ch):
        idx = len(clean)
        clean.append(ch)
        if not cur.is_default():
            format_map[idx] = cur.copy()

    while i < n:
        ch = text[i]

        if ch == "[":
            end = text.find("]", i + 1)
            if end == -1:
                _emit(ch)
                i += 1
                continue

            raw_tag = text[i + 1 : end].strip()
            i = end + 1

            if raw_tag == "/":
                if len(stack) > 1:
                    cur = stack.pop()
                else:
                    cur = Style()
                continue

            if raw_tag.startswith("/"):
                name = raw_tag[1:]
                _reset_style_arg(cur, name)
                stack[-1] = cur.copy()
                continue

            args = [a for a in raw_tag.split(";") if a.strip()]

            probe = cur.copy()
            if _apply_tag_args(probe, args):
                stack.append(cur.copy())
                cur = probe
            continue

        if ch == ESCAPE_CHAR:
            if i + 1 >= n:
                _emit(ch)
                i += 1
                continue

            nxt = text[i + 1]
            if nxt == ESCAPE_CHAR:
                _emit(ESCAPE_CHAR)
                i += 2
                continue

            end = text.find(ESCAPE_CHAR, i + 1)
            if end == -1:
                _emit(ch)
                i += 1
                continue

            tag = text[i + 1 : end]
            i = end + 1
            if not tag:
                continue

            cmd = tag[0]
            args_str = tag[1:]
            if args_str.startswith("-"):
                args_str = args_str[1:]
            args = [a for a in args_str.split("-") if a] if args_str else []

            if cmd == "c" and args:
                color = resolve_color(args[0])
                if color is not None:
                    cur.color = color
            elif cmd == "r":
                cur = Style()
                stack = [cur.copy()]
            continue

        _emit(ch)
        i += 1

    return "".join(clean), format_map