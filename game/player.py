import arcade
from PIL import Image

from paths import image
from settings import TILE_SIZE

BASE_COLOR = "#4cd964"

MARKER_BASE = (0x4C, 0xD9, 0x64)
MARKER_STRIPE = (0xD4, 0xFF, 0xD9)
MARKER_SHADE = (0x1E, 0x5C, 0x2E)
MARKER_STRIPE_SHADE = (0x8E, 0xFF, 0x9E)


def _hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _mix(c1, c2, t: float):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def _build_color_map(base_hex: str):
    """
    Строит таблицу замены маркерных цветов спрайта на оттенки выбранного
    базового цвета. Используются четыре опорных цвета: основной, тень,
    полоса и тень полосы.
    """
    base = _hex_to_rgb(base_hex)
    black = (0, 0, 0)
    white = (255, 255, 255)

    shade = _mix(base, black, 0.55)
    stripe = _mix(base, white, 0.65)
    stripe_shade = _mix(stripe, base, 0.25)

    return {
        MARKER_BASE: base,
        MARKER_SHADE: shade,
        MARKER_STRIPE: stripe,
        MARKER_STRIPE_SHADE: stripe_shade,
    }


def _recolor_texture(texture: arcade.Texture, color_map) -> arcade.Texture:
    """Заменяет пиксели маркерных цветов на соответствующие из color_map."""
    img = texture.image.convert("RGBA")
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            key = (r, g, b)
            if key in color_map:
                nr, ng, nb = color_map[key]
                px[x, y] = (nr, ng, nb, a)
    return arcade.Texture(image=img)


class Player(arcade.Sprite):
    """
    Спрайт игрока с покадровой анимацией ходьбы и бега.

    Спрайт-лист нарезается на кадры один раз. Перекрашивание выполняется
    через маркерные цвета: при смене базового цвета строится таблица замены,
    и оба листа (walk/run) пересоздаются. Переключение листов идёт через
    sync_sheet(), чтобы не терять текущий кадр.
    """

    SPRITE_W = 18
    SPRITE_H = 20
    SPACING = 1
    SHEET_PATH = image("characters/player.png")
    SCALE = 1
    speed = 1.0
    RUN_MULT = 2
    ANIM_FRAME_TIME = 0.15

    def __init__(self, base_color: str = BASE_COLOR):
        super().__init__()
        self.scale = self.SCALE
        self.foot_offset_y = TILE_SIZE // 4

        sheet = arcade.SpriteSheet(self.SHEET_PATH)

        self._raw_walk = []
        self._raw_run = []

        for row in range(4):
            for col in range(3):
                x = col * (self.SPRITE_W + self.SPACING)
                y = row * (self.SPRITE_H + self.SPACING)
                tex = sheet.get_texture(arcade.LBWH(x, y, self.SPRITE_W, self.SPRITE_H))
                self._raw_walk.append(tex)

        for row in range(4, 8):
            for col in range(3):
                x = col * (self.SPRITE_W + self.SPACING)
                y = row * (self.SPRITE_H + self.SPACING)
                tex = sheet.get_texture(arcade.LBWH(x, y, self.SPRITE_W, self.SPRITE_H))
                self._raw_run.append(tex)

        self.direction = 0
        self.cur_frame = 1
        self.anim_time = 0.0
        self.walking = False
        self.running = False

        self.walk_sheet = []
        self.run_sheet = []
        self.set_base_color(base_color, keep_state=False)

        self.sheet = self.walk_sheet
        self.texture = self.sheet[self.direction * 3 + 1]

        self.is_moving = False
        self.target_x = self.center_x
        self.target_y = self.bottom

    def set_base_color(self, base_color: str, keep_state: bool = True):
        """Перекрашивает оба листа в новый цвет и при необходимости обновляет кадр."""
        color_map = _build_color_map(base_color)

        self.walk_sheet = [_recolor_texture(tex, color_map) for tex in self._raw_walk]
        self.run_sheet = [_recolor_texture(tex, color_map) for tex in self._raw_run]

        if not keep_state:
            return

        want_run = self.running and self.walking
        self.sheet = self.run_sheet if want_run else self.walk_sheet
        self.texture = self.sheet[self.direction * 3 + self.cur_frame]

    def set_direction(self, direction):
        if self.direction != direction:
            self.direction = direction
            self.cur_frame = 1
            self.anim_time = 0.0
            self.texture = self.sheet[self.direction * 3 + 1]

    def start_walk(self):
        if not self.walking:
            self.walking = True
            self.cur_frame = 1
            self.anim_time = 0.0

    def stop_walk(self):
        """Останавливает анимацию и возвращает кадр покоя для текущего листа."""
        if self.walking:
            self.walking = False
            self.cur_frame = 1
            self.anim_time = 0.0
            self.texture = self.sheet[self.direction * 3 + 1]

    def set_running(self, running: bool):
        self.running = running

    def sync_sheet(self):
        """Переключает лист кадров под текущий режим (бег/ходьба)."""
        want_run = self.running and self.walking
        new_sheet = self.run_sheet if want_run else self.walk_sheet
        if self.sheet is new_sheet:
            return
        self.sheet = new_sheet
        self.cur_frame = 1
        self.anim_time = 0.0
        self.texture = self.sheet[self.direction * 3 + 1]

    def update_animation(self, delta_time):
        if not self.walking:
            return
        self.anim_time += delta_time * (2 if self.running else 1)
        if self.anim_time >= self.ANIM_FRAME_TIME:
            self.anim_time = 0.0
            sequence = [0, 1, 2, 1]
            self.cur_frame = (self.cur_frame + 1) % len(sequence)
            self.texture = self.sheet[self.direction * 3 + sequence[self.cur_frame]]

    def place_at_cell(self, col, row):
        self.center_x, self.bottom = self.cell_center_bottom(col, row)

    def cell_center_bottom(self, col, row):
        return (
            col * TILE_SIZE + TILE_SIZE // 2,
            row * TILE_SIZE + self.foot_offset_y,
        )

    def current_cell(self):
        return (
            int(self.center_x // TILE_SIZE),
            int(self.bottom // TILE_SIZE),
        )

    def start_move_to(self, col, row, direction):
        new_x, new_y = self.cell_center_bottom(col, row)
        self.set_direction(direction)
        self.start_walk()
        self.is_moving = True
        self.target_x = new_x
        self.target_y = new_y

    def update_movement(self):
        """
        Продвигает спрайт к цели. Возвращает True, когда цель достигнута.

        Множитель бега применяется только к анимации (см. update_animation),
        а скорость движения настраивается извне через self.speed.
        """
        if not self.is_moving:
            return False

        speed = self.speed * (2 if self.running else 1)

        if self.center_x < self.target_x:
            self.center_x = min(self.center_x + speed, self.target_x)
        elif self.center_x > self.target_x:
            self.center_x = max(self.center_x - speed, self.target_x)

        if self.bottom < self.target_y:
            self.bottom = min(self.bottom + speed, self.target_y)
        elif self.bottom > self.target_y:
            self.bottom = max(self.bottom - speed, self.target_y)

        if self.center_x == self.target_x and self.bottom == self.target_y:
            self.is_moving = False
            return True
        return False