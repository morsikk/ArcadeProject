import os

import arcade

from settings import (
    TILE_SIZE,
    VIEW_TILES_W,
    VIEW_TILES_H,
    DIALOGUE_SKIP_INTERVAL,
)

from .gui import DialogueBox, DialogueManager
from .console import DevConsole, get_console
from .flags import LevelFlags
from .map_data import MapData
from .player import Player


class BaseLevel(arcade.View):
    MAP_PATH = None
    START_CELL = (2, 2)
    DIALOGUE_MANAGER_CLASS = DialogueManager
    SKIP_INTERVAL = DIALOGUE_SKIP_INTERVAL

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

        self.map_data = None
        if self.MAP_PATH:
            self.map_data = MapData(self.MAP_PATH)

        self.dialogue_box = DialogueBox(self.view_w, self.view_h)
        self.dialogue = self.DIALOGUE_MANAGER_CLASS(
            self._level_name(), self.flags, box=self.dialogue_box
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

    def _handle_dialogue_input(self, key, modifiers):
        """
        Обработка клавиш в активном диалоге.

        Z/ENTER:
          - идёт печать -> дописать текущую реплику;
          - печать завершена -> перейти к следующей, начать её печать.
          Если при этом зажат X, следующая реплика печатается мгновенно.

        X:
          - идёт печать -> дописать текущую реплику.
          - после печати сам по себе ничего не переключает.

        C:
          - ускоренный пропуск реплик, основная логика в on_update.
        """
        if not self.dialogue.active:
            return False

        if key == arcade.key.C:
            self.dialogue_box.finish_typing()
            self._skip_timer = 0.0
            return True

        if key == arcade.key.X:
            if self.dialogue_box.typing:
                self.dialogue_box.finish_typing()
            return True

        if key in (arcade.key.Z, arcade.key.ENTER):
            x_held = arcade.key.X in self.held_keys
            if self.dialogue_box.typing:
                self.dialogue_box.finish_typing()
            else:
                self.dialogue.advance()
                if x_held and self.dialogue.active:
                    self.dialogue_box.finish_typing()
            return True

        return False

    def on_key_press(self, key, modifiers):
        if key in DevConsole.OPEN_KEYS and (modifiers & arcade.key.MOD_SHIFT):
            self.dev_console.toggle()
            return
        if self.dev_console.active:
            if self.dev_console.on_key_press(key, modifiers):
                return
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
        if self.player.direction == 0:
            return 0, -1
        if self.player.direction == 1:
            return 0, 1
        if self.player.direction == 2:
            return -1, 0
        if self.player.direction == 3:
            return 1, 0
        return 0, 0

    def _try_interact(self):
        if not self.map_data:
            return
        col, row = self.player.current_cell()
        dx, dy = self._facing_delta()
        target = (col + dx, row + dy)

        dialogue_path = self.map_data.talkable_cells.get(target)
        if dialogue_path:
            started = self.dialogue.start(dialogue_path)
            if started:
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

    def on_update(self, delta_time):
        self.dev_console.update(delta_time)

        if self.dialogue.active:
            if arcade.key.C in self.held_keys:
                self.dialogue_box.finish_typing()
                self._skip_timer += delta_time
                if self._skip_timer >= self.SKIP_INTERVAL:
                    self._skip_timer -= self.SKIP_INTERVAL
                    self.dialogue.advance()
                    if self.dialogue.active:
                        self.dialogue_box.finish_typing()
            self.dialogue_box.update(delta_time)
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
            if dx != 0 or dy != 0:
                self.player.set_direction(direction)
                if not self._try_start_step(dx, dy, direction):
                    self.player.stop_walk()
            else:
                self.player.stop_walk()

        self.player.sync_sheet()

        self.player.update_animation(delta_time)
        self._update_camera()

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

        self.window.default_camera.use()
        self.dialogue_box.draw_text()

        if self.dev_console.show_grid:
            self._draw_pixel_grid()

        self.dev_console.draw(self.window)

    def _cmd_say(self, args=""):
        if args.strip().lower() in ("?", "help"):
            self.dev_console.log("usage: say <text>", color="green")
            self.dev_console.log("displays a dialogue with the entered line", color="yellow")
            return

        if not self.dev_console.dev_mode and self.dialogue.active:
            self.dev_console.log(
                "say is only available outside dialogue [yellow](enable dev mode to bypass)[/]",
            )
            return

        text = args.strip()
        if not text:
            self.dev_console.log("usage: say <text>", color="green")
            self.dev_console.log("displays a dialogue with the entered line", color="yellow")
            return

        started = self.dialogue.start_str(text)
        if started:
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