import arcade

from paths import font, sound
from settings import DIALOGUE_SOUND_VOLUME
from ..formatting import DEFAULT_COLOR
from .panel import NineSlicePanel
from .text import PixelText


class DialogueBox:
    MARGIN = 4
    PADDING_X = 8
    PADDING_Y = 4
    LINE_SPACING = 4
    MAX_LINES = 3
    TEXT_Y_OFFSET = 3

    FONT_PATH = font("Morsipix.ttf")
    FONT_FAMILY = "MorsiPix"

    FONT_SIZE = 8
    GLYPH_MAX_HEIGHT = 10
    LINE_HEIGHT = 10

    VOWELS = set("аеёиоуыэюяАЕЁИОУЫЭЮЯaeiouyAEIOUY")
    MAX_BUFFER = 4
    CHARS_PER_SEC = 40.0
    SOUND_VOLUME = DIALOGUE_SOUND_VOLUME

    NEXT_DELAY = 0.05

    VOWEL_SOUND_MAP = {
        "а": "A",
        "о": "O",
        "у": "U",
        "и": "I",
        "э": "E",
        "ы": "Y",
        "е": "E",
        "ё": "O",
        "ю": "U",
        "я": "A",
        "a": "E",
        "o": "O",
        "u": "U",
        "i": "I",
        "e": "E",
        "y": "Y",
    }

    def __init__(self, view_w, view_h):
        self.view_w = view_w
        self.view_h = view_h
        self.scale = 1
        self.offset = (0, 0)

        self.panel = NineSlicePanel("gui/menu_block.png", cell=8)
        self.text_renderer = PixelText(self.FONT_PATH, self.FONT_FAMILY, self.FONT_SIZE)
        self._calibrate_font()

        self.visible = False
        self._reset_state()

        self.text_objects = []
        self._width_cache = {}
        self._load_sounds()

    def _reset_state(self):
        self._raw_text = ""
        self._raw_format_map = {}
        self._raw_pause_map = {}
        self._raw_next_map = set()
        self._raw_func_map = {}
        self._raw_forced_reply = False

        self._full_lines = []
        self._line_styles = []
        self._visible_lines = []
        self._char_styles = {}
        self._flat = []
        self._print_pos = 0
        self._print_total = 0
        self._typing = False
        self._char_timer = 0.0
        self._buffer = 0
        self._pending = []

        self._pause_map = {}
        self._pause_remaining = 0.0
        self._pause_forced = False
        self._pause_triggered = set()
        self._forced_reply = False

        self._next_map = set()
        self._next_triggered = set()
        self._next_requested = False
        self._next_delay_remaining = 0.0

        self._func_map = {}
        self._func_triggered = set()
        self._pending_func_calls = []

    def _calibrate_font(self):
        real_h = round(self.text_renderer.content_height(self.FONT_SIZE))
        self.GLYPH_MAX_HEIGHT = real_h
        self.LINE_HEIGHT = real_h

    def _load_sounds(self):
        self._sounds = {}
        for key in ("A", "O", "U", "I", "E", "Y", "base"):
            path = sound(f"snd_txt_{key}.wav")
            try:
                self._sounds[key] = arcade.load_sound(path)
            except Exception as e:
                print(f"[SOUND] FAILED {path}: {e}")
                self._sounds[key] = None

    def _play_sound_key(self, key):
        snd = self._sounds.get(key)
        if snd is not None:
            arcade.play_sound(snd, volume=self.SOUND_VOLUME)

    def _play_vowel_sound(self, ch):
        key = self.VOWEL_SOUND_MAP.get(ch.lower())
        if key is not None:
            self._play_sound_key(key)

    # ------------------------------------------------------------------ public

    def set_scale(self, scale, offset=None):
        if offset is not None:
            self.offset = offset
        if scale == self.scale and offset is None:
            return
        self.scale = scale
        self._width_cache.clear()
        if self.visible:
            self._prepare_text(
                self._raw_text,
                self._raw_format_map,
                self._raw_pause_map,
                self._raw_forced_reply,
                self._raw_next_map,
                self._raw_func_map,
            )
            self._visible_lines = list(self._full_lines)
            self._typing = False
            self._pause_remaining = 0.0
            self._pause_forced = False
            self._rebuild_text()

    def show(self, text, format_map=None, pause_map=None, forced_reply=False,
             next_map=None, func_map=None):
        self.visible = True
        self._raw_text = text
        self._raw_format_map = format_map or {}
        self._raw_pause_map = pause_map or {}
        self._raw_next_map = next_map or set()
        self._raw_func_map = func_map or {}
        self._raw_forced_reply = bool(forced_reply)
        self._prepare_text(
            text,
            self._raw_format_map,
            self._raw_pause_map,
            self._raw_forced_reply,
            self._raw_next_map,
            self._raw_func_map,
        )
        self._start_typing()

    def hide(self):
        self.visible = False
        self._reset_state()
        self.text_objects = []

    def finish_typing(self, allow_forced_pause_skip=False, by_x=False):
        if not self._typing or self._forced_reply:
            return False

        # X не должен проматывать текст, если впереди есть форсированная пауза
        if by_x and self.has_forced_pause_ahead():
            return False

        if self._pause_remaining > 0.0 and self._pause_forced:
            if not allow_forced_pause_skip:
                return False

        # --- прогоняем оставшиеся позиции: [func] и [next] ---
        next_fired = False
        start = self._print_pos
        end = len(self._flat)

        for pos in range(start, end):
            if pos in self._func_map and pos not in self._func_triggered:
                self._func_triggered.add(pos)
                for call_str in self._func_map[pos]:
                    self._pending_func_calls.append(call_str)

            if pos in self._next_map and pos not in self._next_triggered:
                self._next_triggered.add(pos)
                next_fired = True

        # --- завершаем печать ---
        self._typing = False
        self._print_pos = self._print_total
        self._buffer = 0
        self._pending = []
        self._pause_remaining = 0.0
        self._pause_forced = False
        self._next_delay_remaining = 0.0
        self._visible_lines = list(self._full_lines)
        self._rebuild_text()
        self._play_sound_key("base")

        if next_fired:
            self._next_requested = True

        return True

    def has_forced_pause_ahead(self):
        if self._pause_remaining > 0.0 and self._pause_forced:
            return True
        for idx, (sec, forced) in self._pause_map.items():
            if forced and idx >= self._print_pos and idx not in self._pause_triggered:
                return True
        return False

    @property
    def typing(self):
        return self._typing

    def is_forced_paused(self):
        return self._pause_remaining > 0.0 and self._pause_forced

    def is_skip_locked(self):
        return self._forced_reply and self._typing

    @property
    def next_requested(self):
        """True, если сработал тег [next] — менеджер должен переключить реплику."""
        return self._next_requested

    def consume_next_request(self):
        """Сбрасывает флаг [next] после обработки менеджером."""
        self._next_requested = False

    @property
    def pending_func_calls(self):
        """Список строк вида '_spawn_monster(Zombie())', накопленных с прошлого чтения."""
        return self._pending_func_calls

    def clear_pending_func_calls(self):
        self._pending_func_calls = []

    # ------------------------------------------------------------------ update

    def update(self, delta_time):
        if not self.visible or not self._typing:
            return

        # --- микро-пауза перед [next] ---
        if self._next_delay_remaining > 0.0:
            self._next_delay_remaining -= delta_time
            if self._next_delay_remaining > 0.0:
                return
            self._next_delay_remaining = 0.0
            # пауза истекла — переключаем реплику
            self._typing = False
            self._buffer = 0
            self._pending = []
            self._pause_remaining = 0.0
            self._pause_forced = False
            self._visible_lines = list(self._full_lines)
            self._rebuild_text()
            self._next_requested = True
            return

        if self._pause_remaining > 0.0:
            self._pause_remaining -= delta_time
            if self._pause_remaining > 0.0:
                return
            self._pause_remaining = 0.0
            self._pause_forced = False

        self._char_timer += delta_time * self.CHARS_PER_SEC
        changed = False

        while self._char_timer >= 1.0 and self._print_pos < self._print_total:
            self._process_position_events()

            if self._try_start_pause():
                self._rebuild_text()
                return

            self._char_timer -= 1.0
            ch = self._flat[self._print_pos][0]

            if ch == " ":
                if self._pending:
                    self._flush_syllable()
                    changed = True
                    continue
                self._print_pos += 1
                self._update_visible_lines()
                changed = True
                continue

            self._pending.append(ch)
            self._print_pos += 1
            self._buffer = len(self._pending)

            if ch in self.VOWELS or self._buffer >= self.MAX_BUFFER:
                self._flush_syllable()
                changed = True

        if self._print_pos >= self._print_total and self._pending:
            self._flush_syllable()
            changed = True

        if (
            self._print_pos >= self._print_total
            and not self._pending
            and self._pause_remaining <= 0.0
            and self._next_delay_remaining <= 0.0
        ):
            self._typing = False

        if changed:
            self._rebuild_text()

    def _process_position_events(self):
        """
        Вызывается перед печатью символа в позиции _print_pos.
        [func=...] выполняется сразу; [next] ставит микро-паузу,
        после которой менеджер переключит реплику.
        """
        pos = self._print_pos

        if pos in self._func_map and pos not in self._func_triggered:
            self._func_triggered.add(pos)
            for call_str in self._func_map[pos]:
                self._pending_func_calls.append(call_str)

        if pos in self._next_map and pos not in self._next_triggered:
            self._next_triggered.add(pos)
            self._next_delay_remaining = self.NEXT_DELAY

    def _try_start_pause(self):
        """Возвращает True, если в текущей позиции стартовала пауза."""
        if self._print_pos >= len(self._flat):
            return False
        if self._print_pos in self._pause_triggered:
            return False
        data = self._pause_map.get(self._print_pos)
        if data is None:
            return False
        if self._pending:
            self._flush_syllable()

        seconds, forced = data
        self._pause_triggered.add(self._print_pos)
        self._pause_remaining = seconds
        self._pause_forced = forced
        return True

    # ------------------------------------------------------------------ draw

    def draw_plate(self):
        if not self.visible:
            return
        x, y, w, h = self._plate_rect()
        self.panel.draw(x, y, w, h)

    def draw_text(self):
        if not self.visible:
            return
        for t in self.text_objects:
            t.draw()

    # ------------------------------------------------------------------ text prep

    def _prepare_text(self, text, format_map=None, pause_map=None,
                      forced_reply=False, next_map=None, func_map=None):
        format_map = format_map or {}
        pause_map = pause_map or {}
        next_map = next_map or set()
        func_map = func_map or {}

        self._forced_reply = bool(forced_reply)
        self._full_lines, self._line_styles = self._wrap_text(text, format_map)

        self._flat = []
        self._char_styles = {}

        clean_to_flat = {}
        clean_pos = 0
        for li, line in enumerate(self._full_lines):
            for ci, ch in enumerate(line):
                flat_idx = len(self._flat)
                self._flat.append((ch, li, ci))
                clean_to_flat[clean_pos] = flat_idx
                st = self._line_styles[li][ci]
                if st is not None and not st.is_default():
                    self._char_styles[(li, ci)] = st
                clean_pos += 1

        def _remap_index_map(index_map):
            out = {}
            for cidx, val in index_map.items():
                j = cidx
                while j not in clean_to_flat and j < len(text):
                    j += 1
                if j in clean_to_flat:
                    target = clean_to_flat[j]
                elif self._flat:
                    target = len(self._flat) - 1
                else:
                    continue
                out.setdefault(target, []).extend(
                    val if isinstance(val, list) else [val]
                )
            return out

        def _remap_index_set(index_set):
            out = set()
            for cidx in index_set:
                j = cidx
                while j not in clean_to_flat and j < len(text):
                    j += 1
                if j in clean_to_flat:
                    out.add(clean_to_flat[j])
                elif self._flat:
                    out.add(len(self._flat) - 1)
            return out

        # Паузы: значения — (seconds, forced)
        adjusted_pause = {}
        for cidx, val in pause_map.items():
            j = cidx
            while j not in clean_to_flat and j < len(text):
                j += 1
            if j in clean_to_flat:
                adjusted_pause[clean_to_flat[j]] = val
            elif self._flat:
                adjusted_pause[len(self._flat) - 1] = val
        self._pause_map = adjusted_pause

        self._next_map = _remap_index_set(next_map)
        self._func_map = _remap_index_map(func_map)

        self._pause_triggered = set()
        self._next_triggered = set()
        self._func_triggered = set()
        self._pause_remaining = 0.0
        self._pause_forced = False
        self._next_requested = False
        self._next_delay_remaining = 0.0
        self._pending_func_calls = []

        self._print_total = sum(1 for (ch, _, _) in self._flat if ch != " ")
        self._print_pos = 0
        self._visible_lines = ["" for _ in self._full_lines]
        self._pending = []
        self._buffer = 0

    def _start_typing(self):
        self._typing = True
        self._char_timer = 0.0
        self._buffer = 0
        self._pending = []
        self._pause_remaining = 0.0
        self._pause_forced = False
        self._pause_triggered = set()
        self._next_triggered = set()
        self._func_triggered = set()
        self._next_delay_remaining = 0.0
        self._visible_lines = ["" for _ in self._full_lines]
        self._rebuild_text()

    def _update_visible_lines(self):
        self._visible_lines = ["" for _ in self._full_lines]
        need = self._print_pos
        for ch, li, ci in self._flat:
            if need <= 0:
                break
            self._visible_lines[li] += ch
            if ch != " ":
                need -= 1

    def _flush_syllable(self):
        if not self._pending:
            return
        vowel_found = any(ch in self.VOWELS for ch in self._pending)
        if vowel_found:
            for ch in self._pending:
                self._play_vowel_sound(ch)
        else:
            self._play_sound_key("base")
        self._pending.clear()
        self._buffer = 0
        self._update_visible_lines()

    # ------------------------------------------------------------------ geometry

    def _plate_w(self):
        return self.view_w - 2 * self.MARGIN

    def _line_h(self):
        return self.LINE_HEIGHT + self.LINE_SPACING

    def _plate_h(self):
        text_h = (
            self.MAX_LINES * self.LINE_HEIGHT + (self.MAX_LINES - 1) * self.LINE_SPACING
        )
        return text_h + 2 * self.PADDING_Y + 2 * self.panel.cell

    def _plate_rect(self):
        x = -self.view_w / 2 + self.MARGIN
        y = -self.view_h / 2 + self.MARGIN
        return x, y, self._plate_w(), self._plate_h()

    def _available_text_width(self):
        _, _, inner_w, _ = self.panel.inner_rect(
            0,
            0,
            self._plate_w(),
            self._plate_h(),
            pad_x=self.PADDING_X,
            pad_y=self.PADDING_Y,
        )
        return max(1, inner_w - 6)

    # ------------------------------------------------------------------ measuring

    def _text_width(self, text):
        text = text.rstrip(" ")
        if not text:
            return 0
        key = ("game", text)
        cached = self._width_cache.get(key)
        if cached is not None:
            return cached
        w = self.text_renderer.measure_game_width(text)
        self._width_cache[key] = w
        return w

    def _text_width_screen(self, text, s):
        text = text.rstrip(" ")
        if not text:
            return 0
        rs = self.text_renderer.raster_scale(s)
        key = ("screen", text, rs)
        cached = self._width_cache.get(key)
        if cached is not None:
            return cached
        t = arcade.Text(
            text,
            0,
            0,
            font_name=self.text_renderer.font,
            font_size=self.text_renderer.font_size * rs,
            anchor_x="left",
            anchor_y="top",
        )
        w = t.content_width
        self._width_cache[key] = w
        return w

    # ------------------------------------------------------------------ wrapping

    def _split_paragraphs(self, text, format_map):
        paragraphs = []
        para_chars = []
        para_styles = []
        pos = 0
        for ch in text:
            if ch == "\n":
                paragraphs.append(("".join(para_chars), list(para_styles)))
                para_chars = []
                para_styles = []
            else:
                para_chars.append(ch)
                para_styles.append(format_map.get(pos))
            pos += 1
        paragraphs.append(("".join(para_chars), list(para_styles)))
        return paragraphs

    def _split_words(self, para_text, para_style):
        words = []
        cur = []
        cur_st = []
        for ch, st in zip(para_text, para_style):
            if ch == " ":
                if cur:
                    words.append(("".join(cur), cur_st))
                    cur = []
                    cur_st = []
                words.append((" ", [st]))
            else:
                cur.append(ch)
                cur_st.append(st)
        if cur:
            words.append(("".join(cur), cur_st))
        return words

    def _layout_paragraph(self, para_text, para_style, max_w, out_lines, out_styles):
        if not para_text:
            out_lines.append("")
            out_styles.append([])
            return

        words = self._split_words(para_text, para_style)
        line = ""
        line_st = []
        for w_text, w_st in words:
            test = line + w_text
            if self._text_width(test.rstrip(" ")) <= max_w or not line:
                line = test
                line_st.extend(w_st)
            else:
                stripped = line.rstrip(" ")
                out_lines.append(stripped)
                out_styles.append(line_st[: len(stripped)])
                line = w_text.lstrip(" ")
                line_st = w_st[len(w_text) - len(line):]
        stripped = line.rstrip(" ")
        out_lines.append(stripped)
        out_styles.append(line_st[: len(stripped)])

    def _hard_wrap(self, line, styles, max_w, final_lines, final_styles):
        if not line:
            final_lines.append("")
            final_styles.append([])
            return
        if self._text_width(line) <= max_w:
            final_lines.append(line)
            final_styles.append(styles)
            return

        cur = ""
        cur_st = []
        for ch, st in zip(line, styles):
            test = cur + ch
            if self._text_width(test.rstrip(" ")) <= max_w or not cur:
                cur = test
                cur_st.append(st)
            else:
                stripped = cur.rstrip(" ")
                final_lines.append(stripped)
                final_styles.append(cur_st[: len(stripped)])
                cur = ch
                cur_st = [st]
        if cur:
            stripped = cur.rstrip(" ")
            final_lines.append(stripped)
            final_styles.append(cur_st[: len(stripped)])

    def _wrap_text(self, text, format_map):
        max_w = self._available_text_width()
        paragraphs = self._split_paragraphs(text, format_map)

        out_lines = []
        out_styles = []
        for para_text, para_style in paragraphs:
            self._layout_paragraph(para_text, para_style, max_w, out_lines, out_styles)

        final_lines = []
        final_styles = []
        for line, styles in zip(out_lines, out_styles):
            self._hard_wrap(line, styles, max_w, final_lines, final_styles)

        return final_lines[: self.MAX_LINES], final_styles[: self.MAX_LINES]

    # ------------------------------------------------------------------ rendering

    def _rebuild_text(self):
        self.text_objects = []
        if not self._visible_lines:
            return

        s = self.scale
        ox, oy = self.offset
        x, y, w, h = self._plate_rect()

        screen_cx = ox + (self.view_w * s) / 2
        screen_cy = oy + (self.view_h * s) / 2

        tx_game = x + self.PADDING_X + self.panel.cell
        ty_game = (
            y
            + h
            - self.PADDING_Y
            - self.panel.cell
            - self.LINE_SPACING / 2
            + self.TEXT_Y_OFFSET
        )

        tx_screen = round(screen_cx + tx_game * s)
        ty_screen = round(screen_cy + ty_game * s)
        line_h_screen = round(self._line_h() * s)

        for i, line in enumerate(self._visible_lines):
            if not line:
                continue
            y_line = ty_screen - i * line_h_screen
            self._build_colored_line(line, i, tx_screen, y_line, s)

    def _build_colored_line(self, line, line_idx, x_screen, y_screen, s):
        # Разбиваем строку на сегменты одинакового цвета — так arcade.Text
        # рисует меньше объектов и не страдает от лишних переключений цвета.
        segments = []
        cur_color = DEFAULT_COLOR
        buf = []
        start_idx = 0

        for ci, ch in enumerate(line):
            st = self._char_styles.get((line_idx, ci))
            color = st.color if st is not None else DEFAULT_COLOR
            if color != cur_color:
                if buf:
                    segments.append(("".join(buf), cur_color, start_idx))
                    buf = []
                cur_color = color
                start_idx = ci
            buf.append(ch)
        if buf:
            segments.append(("".join(buf), cur_color, start_idx))

        for seg_text, color, idx in segments:
            if not seg_text:
                continue
            prefix = line[:idx]
            x_off_screen = self._text_width_screen(prefix, s) if prefix else 0
            t = self.text_renderer.make(
                seg_text,
                round(x_screen + x_off_screen),
                round(y_screen),
                scale=s,
                color=color,
                anchor_x="left",
                anchor_y="top",
            )
            self.text_objects.append(t)