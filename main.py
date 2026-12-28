import arcade

from game.levels.test1 import Test1
from game.console import get_console
from settings import SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE

arcade.SpriteList.DEFAULT_TEXTURE_FILTER = arcade.gl.NEAREST, arcade.gl.NEAREST


def main():
    """
    Точка входа: создаёт окно и запускает стартовый уровень.

    Синглтон консоли инициализируется заранее, чтобы состояние dev-режима
    переживало смену уровней.
    """
    _ = get_console()
    window = arcade.Window(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, resizable=True)
    game = Test1()
    window.show_view(game)
    arcade.run()


if __name__ == "__main__":
    main()