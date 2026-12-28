import arcade

from settings import TILE_SIZE


class MapData:
    """
    Обёртка над Tiled-картой: слои, коллизии и интерактивные клетки.

    Коллизии и talkable-клетки извлекаются из свойств спрайтов слоёв
    и переводятся в целочисленные координаты сетки.
    """

    def __init__(self, path):
        self.path = path
        self.tile_map = arcade.load_tilemap(
            path,
            scaling=1,
            use_spatial_hash=True,
        )

        self.grass_layer = self.tile_map.sprite_lists.get("grass")
        self.path_layer = self.tile_map.sprite_lists.get("path")
        self.objects_layer = self.tile_map.sprite_lists.get("objects")
        self.collision_layer = self.tile_map.sprite_lists.get("collision")

        self.blocked_cells = set()
        if self.collision_layer:
            for sprite in self.collision_layer:
                col = int(sprite.center_x // TILE_SIZE)
                row = int(sprite.center_y // TILE_SIZE)
                self.blocked_cells.add((col, row))

        self.talkable_cells = {}
        utility_layer = self.tile_map.sprite_lists.get("utility")
        if utility_layer:
            for sprite in utility_layer:
                props = getattr(sprite, "properties", None)
                if props and props.get("dialogue_path"):
                    col = int(sprite.center_x // TILE_SIZE)
                    row = int(sprite.center_y // TILE_SIZE)
                    self.talkable_cells[(col, row)] = props["dialogue_path"]

        self.width = self.tile_map.width
        self.height = self.tile_map.height
        self.pixel_width = self.width * TILE_SIZE
        self.pixel_height = self.height * TILE_SIZE

    def cell_is_free(self, col, row):
        if not (0 <= col < self.width and 0 <= row < self.height):
            return False
        return (col, row) not in self.blocked_cells

    def draw(self):
        if self.grass_layer:
            self.grass_layer.draw()
        if self.path_layer:
            self.path_layer.draw()
        if self.objects_layer:
            self.objects_layer.draw()