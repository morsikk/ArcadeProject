from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

ASSETS_DIR = BASE_DIR / "assets"
DIALOGS_DIR = ASSETS_DIR / "dialogues"
TILED_DIR = ASSETS_DIR / "tiled"
IMAGES_DIR = ASSETS_DIR / "images"
SOUNDS_DIR = ASSETS_DIR / "sounds"
FONTS_DIR = ASSETS_DIR / "fonts"


def image(rel):
    return str(IMAGES_DIR / rel)


def dialog(rel):
    return str(DIALOGS_DIR / rel)


def tiled(rel):
    return str(TILED_DIR / rel)


def sound(rel):
    return str(SOUNDS_DIR / rel)


def font(rel):
    return str(FONTS_DIR / rel)