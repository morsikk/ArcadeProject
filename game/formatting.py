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
    "lgray": arcade.color.LIGHT_GRAY,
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
BACKSLASH_ESCAPE = "\\"


def resolve_color(value):
    v = value.strip().lower()
    if v in COLORS:
        return COLORS[v]
    if v.startswith("#"):
        v = v[1:]
    if len(v) == 6:
        try:
            return (
                int(v[0:2], 16),
                int(v[2:4], 16),
                int(v[4:6], 16),
                255,
            )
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


def _apply_tag_args(style, args):
    changed = False
    for arg in args:
        arg = arg.strip()
        if not arg:
            continue
        if "=" in arg:
            key, _, value = arg.partition("=")
            if key.strip().lower() == "color":
                c = resolve_color(value)
                if c is not None and c != style.color:
                    style.color = c
                    changed = True
            continue
        low = arg.lower()
        if low == "bold" and not style.bold:
            style.bold = True
            changed = True
        elif low == "italic" and not style.italic:
            style.italic = True
            changed = True
    return changed


def _reset_style_arg(style, name):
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


def _parse_pause_tag(raw_tag):
    """
    Поддерживаемые формы:
        [pause]                -> (1.0, False)
        [pause=<float>]        -> (<float>, False)
        [pause=forced]         -> (1.0, True)
        [pause=<float>=forced] -> (<float>, True)
    Возвращает None, если тег не является pause-тегом.
    """
    low = raw_tag.lower()
    if not low.startswith("pause"):
        return None
    rest = raw_tag[5:].strip()
    if rest == "":
        return (1.0, False)

    if rest.startswith("="):
        body = rest[1:].strip()
        forced = False
        parts = body.split("=")
        if len(parts) == 2 and parts[1].strip().lower() == "forced":
            forced = True
            seconds_str = parts[0]
        elif len(parts) == 1:
            seconds_str = parts[0]
        else:
            return None
        try:
            seconds = float(seconds_str.strip())
        except ValueError:
            return None
        return (seconds, forced) if seconds >= 0 else None

    if rest.lower() == "forced":
        return (1.0, True)

    return None


def parse_formatting(text):
    """
    Разбирает размеченный текст и возвращает
        (clean_text, format_map, pause_map, forced_reply, next_map, func_map)

    clean_text  : текст без тегов (для отображения)
    format_map  : {индекс_символа_в_clean: Style}
    pause_map   : {индекс_символа_в_clean: (seconds, forced)}
    forced_reply: True, если в тексте встретился тег [forced]
    next_map    : set индексов clean-текста, где стоит тег [next]
    func_map    : {индекс_символа_в_clean: [строки вызовов функций]}
    """
    clean = []
    format_map = {}
    pause_map = {}
    next_map = set()
    func_map = {}
    forced_reply = False
    cur = Style()
    stack = [cur.copy()]
    i = 0
    n = len(text)

    def emit(ch):
        idx = len(clean)
        clean.append(ch)
        if not cur.is_default():
            format_map[idx] = cur.copy()

    def add_pause(idx, seconds, forced):
        prev = pause_map.get(idx)
        if prev is None:
            pause_map[idx] = (seconds, forced)
        else:
            pause_map[idx] = (max(prev[0], seconds), prev[1] or forced)

    while i < n:
        ch = text[i]

        # --- экранирование обратным слэшем ---
        if ch == BACKSLASH_ESCAPE:
            if i + 1 >= n:
                emit(ch)
                i += 1
                continue
            nxt = text[i + 1]
            if nxt in ("[", "]", "|", "\\"):
                emit(nxt)
                i += 2
                continue
            emit(ch)
            i += 1
            continue

        if ch == "[":
            end = _find_closing(text, i + 1, "]")
            if end == -1:
                emit(ch)
                i += 1
                continue

            raw_tag = text[i + 1 : end].strip()
            i = end + 1
            low = raw_tag.lower()

            # --- [forced] ---
            if low == "forced":
                forced_reply = True
                continue

            # --- [next] ---
            if low == "next":
                next_map.add(len(clean))
                continue

            # --- [func=...] ---
            if low.startswith("func="):
                body = raw_tag[5:].strip()
                if body:
                    func_map.setdefault(len(clean), []).append(body)
                continue

            # --- [pause...] ---
            pause = _parse_pause_tag(raw_tag)
            if pause is not None:
                add_pause(len(clean), *pause)
                continue

            # --- закрывающие / стилевые теги ---
            if raw_tag == "/":
                cur = stack.pop() if len(stack) > 1 else Style()
                continue

            if raw_tag.startswith("/"):
                _reset_style_arg(cur, raw_tag[1:])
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
                emit(ch)
                i += 1
                continue

            nxt = text[i + 1]
            if nxt == ESCAPE_CHAR:
                emit(ESCAPE_CHAR)
                i += 2
                continue

            end = _find_closing(text, i + 1, ESCAPE_CHAR)
            if end == -1:
                emit(ch)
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

        emit(ch)
        i += 1

    return (
        "".join(clean),
        format_map,
        pause_map,
        forced_reply,
        next_map,
        func_map,
    )


def _find_closing(text, start, closing):
    """Ищет closing начиная с start, пропуская экранированные символы \\X."""
    i = start
    n = len(text)
    while i < n:
        if text[i] == BACKSLASH_ESCAPE and i + 1 < n:
            i += 2
            continue
        if text[i] == closing:
            return i
        i += 1
    return -1
