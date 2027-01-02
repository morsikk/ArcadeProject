import arcade


class PixelText:
    """
    Рендерит текст пиксельным шрифтом с целочисленной растеризацией.

    Глифы растеризуются в размере FONT_SIZE * raster_scale(scale), то есть
    всегда в целых пикселях — иначе шрифт мылится. Позиция и ширина при этом
    измеряются в игровых пикселях (при scale=1) и уже потом масштабируются.
    """

    def __init__(self, font_path: str, font_family: str, font_size: int = 8):
        arcade.load_font(font_path)
        self.font = font_family
        self.font_size = font_size

    def raster_scale(self, scale: float) -> int:
        """Округлённый до целого масштаб растеризации глифов."""
        return max(1, int(round(scale)))

    def make(
        self,
        text: str,
        x_screen: float,
        y_screen: float,
        scale: float = 1,
        color=arcade.color.WHITE,
        anchor_x="left",
        anchor_y="top",
    ) -> arcade.Text:
        """Создаёт arcade.Text с растеризацией под округлённый масштаб."""
        rs = self.raster_scale(scale)
        return arcade.Text(
            text,
            x_screen,
            y_screen,
            font_name=self.font,
            font_size=self.font_size * rs,
            anchor_x=anchor_x,
            anchor_y=anchor_y,
            color=color,
        )

    def text_width(self, text_obj: arcade.Text) -> float:
        """Возвращает ширину уже созданного текстового объекта."""
        width = getattr(text_obj, "content_width", None)
        if width is None:
            width = getattr(text_obj, "width", 0)
        return width

    def measure_game_width(self, text: str, font_size: float = None) -> float:
        """Ширина строки в игровых пикселях (при scale=1)."""
        if not text:
            return 0
        fs = self.font_size if font_size is None else font_size
        t = arcade.Text(
            text,
            0,
            0,
            font_name=self.font,
            font_size=fs,
            anchor_x="left",
            anchor_y="top",
        )
        return t.content_width

    def content_height(self, font_size: float = None) -> float:
        """Высота одной строки в игровых пикселях."""
        fs = self.font_size if font_size is None else font_size
        t = arcade.Text(
            "A",
            0,
            0,
            font_name=self.font,
            font_size=fs,
            anchor_x="left",
            anchor_y="top",
        )
        return t.content_height
