import arcade

from .text_base import BaseTextBox
from ..formatting import DEFAULT_COLOR

YELLOW = arcade.color.YELLOW


class ChoiceBox(BaseTextBox):
    """
    Плашка выбора варианта ответа (2 варианта: слева/справа).
    Без реплики — вопрос показывается отдельным DialogueBox до этого.
    """

    MAX_LINES = 2
    OPTION_Y_OFFSET = 4  # зазор сверху (от внутреннего края)
    OPTION_BOTTOM_PAD = 4  # зазор снизу (от внутреннего края)
    OPTION_ROW_H = 16
    OPTION_LINE_SPACING = 2
    OPTION_MIN_H = 10

    def __init__(self, view_w, view_h):
        super().__init__(view_w, view_h)
        self._reset_choice_state()

    # ------------------------------------------------------------------ state

    def _reset_state(self):
        super()._reset_state()
        self._reset_choice_state()

    def _reset_choice_state(self):
        self._options = []
        self._selected = 0
        self._confirmed = False
        self._confirmed_index = None
        self._option_text_objects = []
        self._option_lines = []
        self._option_line_h = self.OPTION_MIN_H

    # ------------------------------------------------------------------ public

    def show(self, options, prompt_text=None):
        """
        options: [A, B] — два варианта.
        prompt_text: необязательный текст вопроса; сейчас не рисуется
                     (вопрос показывается обычной репликой до выбора).
        """
        self.visible = True
        self._options = list(options[:2])
        while len(self._options) < 2:
            self._options.append("")
        self._selected = 0
        self._confirmed = False
        self._confirmed_index = None
        self._rebuild_option_layout()
        self._rebuild_options()

    def _on_rescale(self):
        self._rebuild_option_layout()
        self._rebuild_options()

    # ------------------------------------------------------------------ input

    def move_left(self):
        if self._confirmed:
            return
        self._selected = 0
        self._rebuild_options()

    def move_right(self):
        if self._confirmed:
            return
        self._selected = 1
        self._rebuild_options()

    def confirm(self):
        if self._confirmed:
            return None
        self._confirmed = True
        self._confirmed_index = self._selected
        self._rebuild_options()
        return self._confirmed_index

    @property
    def confirmed(self):
        return self._confirmed

    @property
    def confirmed_index(self):
        return self._confirmed_index

    @property
    def selected_index(self):
        return self._selected

    def handle_key(self, key):
        if not self.visible:
            return None
        if key in (arcade.key.LEFT, arcade.key.A):
            self.move_left()
        elif key in (arcade.key.RIGHT, arcade.key.D):
            self.move_right()
        elif key in (arcade.key.Z, arcade.key.ENTER):
            return self.confirm()
        return None

    # ------------------------------------------------------------------ layout / wrapping

    def _option_half_width(self):
        _, _, inner_w, _ = self.panel.inner_rect(
            0,
            0,
            self._plate_w(),
            self._plate_h(),
            pad_x=self.PADDING_X,
            pad_y=self.PADDING_Y,
        )
        return max(1, inner_w / 2 - 4)

    def _wrap_option(self, text, max_w):
        if not text:
            return [""]

        words = []
        cur = ""
        for ch in text:
            if ch == " ":
                if cur:
                    words.append(cur)
                    cur = ""
                words.append(" ")
            else:
                cur += ch
        if cur:
            words.append(cur)

        lines = []
        line = ""
        for w in words:
            test = line + w
            if self._text_width(test.rstrip(" ")) <= max_w or not line:
                line = test
            else:
                lines.append(line.rstrip(" "))
                line = w.lstrip(" ")
        if line:
            lines.append(line.rstrip(" "))

        final = []
        for ln in lines:
            if self._text_width(ln) <= max_w:
                final.append(ln)
                continue
            cur = ""
            for ch in ln:
                test = cur + ch
                if self._text_width(test) <= max_w or not cur:
                    cur = test
                else:
                    final.append(cur)
                    cur = ch
            if cur:
                final.append(cur)
        return final or [""]

    def _rebuild_option_layout(self):
        max_w = self._option_half_width()
        self._option_lines = [self._wrap_option(opt, max_w) for opt in self._options]
        self._option_line_h = self.LINE_HEIGHT

    # ------------------------------------------------------------------ geometry

    def _options_block_h(self):
        max_opt_lines = max((len(lines) for lines in self._option_lines), default=1)
        return (
            max_opt_lines * self._option_line_h
            + max(0, max_opt_lines - 1) * self.OPTION_LINE_SPACING
        )

    def _plate_h(self):
        base_h = self._min_plate_h()
        needed = (
            self.OPTION_Y_OFFSET
            + self._options_block_h()
            + self.OPTION_BOTTOM_PAD
            + 2 * self.PADDING_Y
            + 2 * self.panel.cell
        )
        return max(base_h, needed)

    # ------------------------------------------------------------------ rendering

    def _screen_origin(self):
        s = self.scale
        ox, oy = self.offset
        x, y, w, h = self._plate_rect()
        screen_cx = ox + (self.view_w * s) / 2
        screen_cy = oy + (self.view_h * s) / 2
        return s, x, y, w, h, screen_cx, screen_cy

    def _rebuild_options(self):
        self._option_text_objects = []
        if not self.visible:
            return

        s, x, y, w, h, screen_cx, screen_cy = self._screen_origin()

        inner_x, inner_y, inner_w, inner_h = self.panel.inner_rect(
            x, y, w, h, pad_x=self.PADDING_X, pad_y=self.PADDING_Y
        )

        options_top_game = inner_y + inner_h - self.OPTION_Y_OFFSET
        options_bottom_game = inner_y + self.OPTION_BOTTOM_PAD

        options_h = self._options_block_h()
        zone_h = options_top_game - options_bottom_game
        block_top_game = options_bottom_game + (zone_h + options_h) / 2

        half_w = inner_w / 2
        rs = self.text_renderer.raster_scale(s)

        for i, lines in enumerate(self._option_lines):
            color = (
                YELLOW
                if (
                    i == self._selected
                    or (self._confirmed and i == self._confirmed_index)
                )
                else DEFAULT_COLOR
            )
            half_center_game = inner_x + half_w * (i + 0.5)
            half_center_screen = screen_cx + half_center_game * s

            y_cursor_game = block_top_game
            for ln in lines:
                if ln:
                    t_measure = arcade.Text(
                        ln,
                        0,
                        0,
                        font_name=self.text_renderer.font,
                        font_size=self.text_renderer.font_size * rs,
                        anchor_x="left",
                        anchor_y="top",
                    )
                    lw = t_measure.content_width
                    opt_x = half_center_screen - lw / 2
                    ty_screen = round(screen_cy + y_cursor_game * s)
                    t = self.text_renderer.make(
                        ln,
                        round(opt_x),
                        ty_screen,
                        scale=s,
                        color=color,
                        anchor_x="left",
                        anchor_y="top",
                    )
                    self._option_text_objects.append(t)
                y_cursor_game -= self._option_line_h + self.OPTION_LINE_SPACING

    def draw_text(self):
        if not self.visible:
            return
        for t in self._option_text_objects:
            t.draw()