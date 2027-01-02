import arcade

from paths import image


class NineSlicePanel:
    """
    Панель, нарезанная по технологии 9-slice.

    Рисуется в игровых координатах (центр экрана — (0, 0)).
    Принимает текстуру, режет её на 9 тайлов (4 угла, 4 стороны, заливка)
    и умеет замостить ими прямоугольник любого размера.

    Пример:
        panel = NineSlicePanel("gui/menu_block.png", cell=8)
        panel.draw(x, y, w, h)
        ix, iy, iw, ih = panel.inner_rect(x, y, w, h, pad_x=6, pad_y=6)
    """

    def __init__(self, texture_path: str, cell: int = 8):
        self.cell = cell
        full = arcade.load_texture(image(texture_path))

        c = cell
        self.nw = full.crop(0, 0, c, c)
        self.n = full.crop(c, 0, c, c)
        self.ne = full.crop(2 * c, 0, c, c)

        self.w = full.crop(0, c, c, c)
        self.fill = full.crop(c, c, c, c)
        self.e = full.crop(2 * c, c, c, c)

        self.sw = full.crop(0, 2 * c, c, c)
        self.s = full.crop(c, 2 * c, c, c)
        self.se = full.crop(2 * c, 2 * c, c, c)

        self.arrow_right = full.crop(0, 3 * c, c, c)
        self.arrow_down = full.crop(c, 3 * c, c, c)

    def inner_rect(self, x, y, w, h, pad_x=0, pad_y=0):
        """Возвращает прямоугольник содержимого с учётом рамки и отступов."""
        c = self.cell
        return (
            x + c + pad_x,
            y + c + pad_y,
            w - 2 * (c + pad_x),
            h - 2 * (c + pad_y),
        )

    def draw(self, x, y, w, h):
        """
        Замостивает прямоугольник тайлами панели.

        Заливка и стороны режутся на куски не шире cell, чтобы текстура
        не растягивалась. Углы рисуются последними — так они не перекрываются
        боковыми полосами.
        """
        c = self.cell

        inner_x = x + c
        inner_y = y + c
        inner_w = w - 2 * c
        inner_h = h - 2 * c

        ix = 0
        while ix < inner_w:
            cw = min(c, inner_w - ix)
            iy = 0
            while iy < inner_h:
                ch = min(c, inner_h - iy)
                self._blit(self.fill, inner_x + ix, inner_y + iy, cw, ch)
                iy += c
            ix += c

        ix = 0
        while ix < inner_w:
            cw = min(c, inner_w - ix)
            self._blit(self.n, inner_x + ix, y + h - c, cw, c)
            self._blit(self.s, inner_x + ix, y, cw, c)
            ix += c

        iy = 0
        while iy < inner_h:
            ch = min(c, inner_h - iy)
            self._blit(self.w, x, inner_y + iy, c, ch)
            self._blit(self.e, x + w - c, inner_y + iy, c, ch)
            iy += c

        self._blit(self.nw, x, y + h - c, c, c)
        self._blit(self.ne, x + w - c, y + h - c, c, c)
        self._blit(self.sw, x, y, c, c)
        self._blit(self.se, x + w - c, y, c, c)

    def _blit(self, tex, x, y, w, h):
        arcade.draw_texture_rect(
            tex,
            arcade.LBWH(x, y, w, h),
            angle=0,
            alpha=255,
            pixelated=True,
        )
