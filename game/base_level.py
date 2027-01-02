import os

import arcade

from settings import (
    TILE_SIZE,
    VIEW_TILES_W,
    VIEW_TILES_H,
    DIALOGUE_SKIP_INTERVAL,
)

from .ui import DialogueBox, DialogueManager
from .ui.choice_box import ChoiceBox
from .console import DevConsole, get_console
from .flags import LevelFlags
from .map_data import MapData
from .player import Player


class BaseLevel(arcade.View):
    MAP_PATH = None
    START_CELL = (2, 2)
    DIALOGUE_MANAGER_CLASS = DialogueManager
    SKIP_INTERVAL = DIALOGUE_SKIP_INTERVAL

    # Клавиши, которые считаются "подтверждением/пропуском" в диалоге.
    _CONFIRM_KEYS = (arcade.key.Z, arcade.key.ENTER)
    _SKIP_KEYS = (arcade.key.C,)
    _CANCEL_KEYS = (arcade.key.X,)

    def __init__(self):
        super().__init__()
        self.window = arcade.get_window()
        self.background_color = arcade.color.BLACK

        self.world_camera = arcade.Camera2D()
        self.ui_camera = arcade.Camera2D()
        self.scale = 1

        self.view_w = VIEW_TILES_W * TILE_SIZE
        self.view_h = VIEW_TILES_H * TILE_SIZE

        self.flags = LevelFlags()

        self.map_data = MapData(self.MAP_PATH) if self.MAP_PATH else None

        self.dialogue_box = DialogueBox(self.view_w, self.view_h)
        self.choice_box = ChoiceBox(self.view_w, self.view_h)
        self.dialogue = self.DIALOGUE_MANAGER_CLASS(
            self._level_name(),
            self.flags,
            box=self.dialogue_box,
            level=self,
            choice_box=self.choice_box,
        )

        self.player = self.create_player()
        self.player_list = arcade.SpriteList()
        self.player_list.append(self.player)

        self.held_keys = set()
        self._skip_timer = 0.0
        self._z_consumed = False

        self.dev_console = get_console()

        self._apply_scale()

        self.dev_console.register("say", self._cmd_say)
        self.dev_console.register("player_color", self._cmd_player_color)
        self.dev_console.register("choice", self._cmd_choice)

    # ------------------------------------------------------------------ setup

    def create_player(self):
        player = Player()
        player.place_at_cell(*self.START_CELL)
        return player

    def _level_name(self):
        if not self.MAP_PATH:
            return ""
        return os.path.splitext(os.path.basename(self.MAP_PATH))[0]

    def _apply_scale(self):
        win_w = self.window.width
        win_h = self.window.height

        base_w = self.view_w
        base_h = self.view_h

        scale = win_h / base_h
        draw_h = win_h
        draw_w = round(base_w * scale)
        off_x = (win_w - draw_w) // 2
        off_y = 0

        if draw_w > win_w:
            scale = win_w / base_w
            draw_w = win_w
            draw_h = round(base_h * scale)
            off_x = 0
            off_y = (win_h - draw_h) // 2

        self.scale = scale

        viewport = arcade.LBWH(off_x, off_y, draw_w, draw_h)
        projection = arcade.LRBT(
            -base_w / 2,
            base_w / 2,
            -base_h / 2,
            base_h / 2,
        )

        self.world_camera.viewport = viewport
        self.world_camera.projection = projection
        self.ui_camera.viewport = viewport
        self.ui_camera.projection = projection
        self.ui_camera.position = (0, 0)

        self.dialogue_box.set_scale(scale, offset=(off_x, off_y))
        self.choice_box.set_scale(scale, offset=(off_x, off_y))

        self.window.set_mouse_visible(not self.window.fullscreen)
        self._update_camera()

    def _update_camera(self):
        half_w = self.view_w / 2
        half_h = self.view_h / 2
        cx, cy = self.player.position

        if self.map_data and self.map_data.pixel_width > self.view_w:
            cx = max(half_w, min(cx, self.map_data.pixel_width - half_w))
        elif self.map_data:
            cx = self.map_data.pixel_width / 2

        if self.map_data and self.map_data.pixel_height > self.view_h:
            cy = max(half_h, cy)
        elif self.map_data:
            cy = self.map_data.pixel_height / 2

        self.world_camera.position = (cx, cy)

    # ------------------------------------------------------------------ input

    def _handle_choice_input(self, key):
        """
        Выбор ответа: непропускаем, перехватывает ввод целиком.
        Возвращает True, если клавиша обработана.
        """
        if not self.dialogue.choice_active:
            return False

        result = self.dialogue.choice_box.handle_key(key)
        if result is not None:
            self.dialogue.on_choice_made(result)
            self.on_choice_made(result)
        return True

    def _handle_dialogue_input(self, key, modifiers):
        if not self.dialogue.active:
            return False

        # выбор обрабатывается отдельно и раньше всего
        if self.dialogue.choice_active:
            return self._handle_choice_input(key)

        if self.dialogue_box.is_skip_locked():
            return key in (
                arcade.key.Z,
                arcade.key.ENTER,
                arcade.key.X,
                arcade.key.C,
            )

        if self.dialogue_box.is_forced_paused():
            if key == arcade.key.C:
                self.dialogue_box.finish_typing(allow_forced_pause_skip=True)
                self._skip_timer = 0.0
                return True
            return key in (
                arcade.key.Z,
                arcade.key.ENTER,
                arcade.key.X,
                arcade.key.C,
            )

        if key == arcade.key.C:
            self.dialogue_box.finish_typing(allow_forced_pause_skip=True)
            self._skip_timer = 0.0
            return True

        if key == arcade.key.X:
            if self.dialogue_box.typing:
                self.dialogue_box.finish_typing(by_x=True)
            return True

        if key in (arcade.key.Z, arcade.key.ENTER):
            x_held = arcade.key.X in self.held_keys
            if self.dialogue_box.typing:
                self.dialogue_box.finish_typing()
            else:
                self.dialogue.advance()
                if x_held and self.dialogue.active:
                    self.dialogue_box.finish_typing(by_x=True)
            return True

        return False

    def on_key_press(self, key, modifiers):
        if key in DevConsole.OPEN_KEYS and (modifiers & arcade.key.MOD_SHIFT):
            self.dev_console.toggle()
            return
        if self.dev_console.active:
            self.dev_console.on_key_press(key, modifiers)
            return

        if key == arcade.key.F11:
            self.window.set_fullscreen(not self.window.fullscreen)
            self.window.set_mouse_visible(not self.window.fullscreen)
            self._apply_scale()
            return
        if key == arcade.key.ESCAPE and self.window.fullscreen:
            self.window.set_fullscreen(False)
            self.window.set_mouse_visible(True)
            self._apply_scale()
            return

        if key in (arcade.key.Z, arcade.key.ENTER, arcade.key.C, arcade.key.X):
            self.held_keys.add(key)

        if self._handle_dialogue_input(key, modifiers):
            return
        if self.dialogue.active:
            return

        if key in (arcade.key.Z, arcade.key.ENTER):
            self._z_consumed = True
            self._try_interact()
            return

        self.held_keys.add(key)

    def on_key_release(self, key, modifiers):
        self.held_keys.discard(key)
        if key in (arcade.key.Z, arcade.key.ENTER, arcade.key.X):
            self._z_consumed = False

    def on_text(self, text):
        if self.dev_console.active:
            self.dev_console.on_text(text)

    def on_resize(self, width, height):
        self._apply_scale()

    # ------------------------------------------------------------------ choice hook

    def on_choice_made(self, index):
        """
        Хук уровня: вызывается после подтверждения выбора.
        index: 0 — первый вариант, 1 — второй.
        Переопределяй в конкретном уровне, если нужны флаги/спавн и т.п.
        """
        pass

    # ------------------------------------------------------------------ movement

    def _get_direction(self):
        if arcade.key.UP in self.held_keys or arcade.key.W in self.held_keys:
            return 0, 1, 1
        if arcade.key.DOWN in self.held_keys or arcade.key.S in self.held_keys:
            return 0, -1, 0
        if arcade.key.LEFT in self.held_keys or arcade.key.A in self.held_keys:
            return -1, 0, 2
        if arcade.key.RIGHT in self.held_keys or arcade.key.D in self.held_keys:
            return 1, 0, 3
        return 0, 0, self.player.direction

    def _facing_delta(self):
        return {
            0: (0, -1),
            1: (0, 1),
            2: (-1, 0),
            3: (1, 0),
        }.get(self.player.direction, (0, 0))

    def _try_interact(self):
        if not self.map_data:
            return
        col, row = self.player.current_cell()
        dx, dy = self._facing_delta()
        target = (col + dx, row + dy)

        dialogue_path = self.map_data.talkable_cells.get(target)
        if not dialogue_path:
            return
        if self.dialogue.start(dialogue_path):
            self.held_keys.clear()
            self.player.is_moving = False
            self.player.stop_walk()

    def _try_start_step(self, dx, dy, direction):
        if not self.map_data:
            return False
        col, row = self.player.current_cell()
        ncol, nrow = col + dx, row + dy
        if not self.map_data.cell_is_free(ncol, nrow):
            return False
        self.player.start_move_to(ncol, nrow, direction)
        return True

    # ------------------------------------------------------------------ update

    def on_update(self, delta_time):
        self.dev_console.update(delta_time)

        if self.dialogue.active:
            self.dialogue.update(delta_time)  # ← [next] и [func=...]
            if self.dialogue.choice_active:
                # выбор непропускаем: обычный диалог не обновляем
                self.player.stop_walk()
                self.player.update_animation(delta_time)
                self._update_camera()
                return
            self._update_dialogue(delta_time)
            self.player.stop_walk()
            self.player.update_animation(delta_time)
            self._update_camera()
            return

        self.dialogue_box.update(delta_time)

        self.player.speed = self.dev_console.player_speed_mul
        self.player.set_running(arcade.key.X in self.held_keys)

        if self.player.is_moving:
            self.player.update_movement()
        else:
            dx, dy, direction = self._get_direction()
            if dx or dy:
                self.player.set_direction(direction)
                if not self._try_start_step(dx, dy, direction):
                    self.player.stop_walk()
            else:
                self.player.stop_walk()

        self.player.sync_sheet()
        self.player.update_animation(delta_time)
        self._update_camera()

    def _update_dialogue(self, delta_time):
        # Удержание C — ускоренный пропуск реплик с интервалом SKIP_INTERVAL.
        if arcade.key.C in self.held_keys and not self.dialogue_box.is_skip_locked():
            self.dialogue_box.finish_typing(allow_forced_pause_skip=True)
            self._skip_timer += delta_time
            if self._skip_timer >= self.SKIP_INTERVAL:
                self._skip_timer -= self.SKIP_INTERVAL
                self.dialogue.advance()
                if self.dialogue.active:
                    self.dialogue_box.finish_typing(allow_forced_pause_skip=True)
        self.dialogue_box.update(delta_time)

    # ------------------------------------------------------------------ draw

    def _draw_pixel_grid(self):
        vp = self.world_camera.viewport
        left, bottom = vp.left, vp.bottom
        vw, vh = vp.width, vp.height

        scale = self.scale
        if scale <= 0:
            return

        step = scale
        x0, y0 = left, bottom
        x1, y1 = left + vw, bottom + vh
        color = (255, 255, 255, 40)

        x = x0
        while x <= x1 + 0.01:
            arcade.draw_line(x, y0, x, y1, color, 1)
            x += step

        y = y0
        while y <= y1 + 0.01:
            arcade.draw_line(x0, y, x1, y, color, 1)
            y += step

    def on_draw(self):
        self.window.clear(viewport=(0, 0, self.window.width, self.window.height))

        self.world_camera.use()
        if self.map_data:
            self.map_data.draw()
        self.player_list.draw()

        self.ui_camera.use()
        self.dialogue_box.draw_plate()
        self.choice_box.draw_plate()

        # Текст рисуется в default-камере, чтобы не зависеть от UI-скейла.
        self.window.default_camera.use()
        self.dialogue_box.draw_text()
        self.choice_box.draw_text()

        if self.dev_console.show_grid:
            self._draw_pixel_grid()

        self.dev_console.draw(self.window)

    # ------------------------------------------------------------------ dev-консоль

    def _cmd_say(self, args=""):
        if args.strip().lower() in ("?", "help"):
            self.dev_console.log("usage: say <text>", color="green")
            self.dev_console.log(
                "displays a dialogue with the entered line", color="yellow"
            )
            return

        if not self.dev_console.dev_mode:
            self.dev_console.log("dev mode required", color="red")
            return

        text = args.strip()
        if not text:
            self.dev_console.log("usage: say <text>", color="green")
            self.dev_console.log(
                "displays a dialogue with the entered line", color="yellow"
            )
            return

        if self.dialogue.start_str(text):
            self.held_keys.clear()
            self.player.is_moving = False
            self.player.stop_walk()
        else:
            self.dev_console.log("failed to start dialogue")

    def _cmd_player_color(self, args=""):
        if args.strip().lower() in ("?", "help"):
            self.dev_console.log("usage: player_color <HEX>", color="green")
            self.dev_console.log("recolors the player", color="yellow")
            return

        if not self.dev_console.dev_mode:
            self.dev_console.log("dev mode required", color="red")
            return

        raw = args.strip()
        if not raw:
            self.dev_console.log("usage: player_color <HEX>", color="green")
            self.dev_console.log("recolors the player", color="yellow")
            return

        hex_str = raw.lstrip("#")
        if len(hex_str) != 6:
            self.dev_console.log("usage: player_color <HEX>", color="green")
            self.dev_console.log("recolors the player", color="yellow")
            return

        try:
            int(hex_str, 16)
        except ValueError:
            self.dev_console.log("usage: player_color <HEX>", color="green")
            self.dev_console.log("recolors the player", color="yellow")
            return

        try:
            self.player.set_base_color("#" + hex_str)
            self.dev_console.log(f"player color = #{hex_str}")
        except Exception as e:
            self.dev_console.log(f"error: {e}", color="red")

    def _cmd_choice(self, args=""):
        if args.strip().lower() in ("?", "help"):
            self.dev_console.log("usage: choice <A>; <B>", color="green")
            self.dev_console.log("shows a choice box with two options", color="yellow")
            return

        if not self.dev_console.dev_mode:
            self.dev_console.log("dev mode required", color="red")
            return

        options = DevConsole.parse_choice_args(args)
        if options is None or len(options) < 2:
            self.dev_console.log("usage: choice <A>; <B>", color="green")
            self.dev_console.log("shows a choice box with two options", color="yellow")
            return

        if not self.dialogue.start_choice(options):
            self.dev_console.log("failed to start choice", color="red")
            return

        self.held_keys.clear()
        self.player.is_moving = False
        self.player.stop_walk()