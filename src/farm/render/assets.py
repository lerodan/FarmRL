"""Load the images in `assets/` and scale them to world sizes.

Loading needs an initialized pygame display (a dummy one is fine), because images are
converted to the display's pixel format.
"""

import os
from dataclasses import dataclass
from pathlib import Path

import pygame

# Logical name -> file in the assets directory.
REQUIRED_FILES = {
    "grass": "grass.png",
    "floor_plants": "floor_plants.png",
    "plants": "plants.png",
    "courtyard": "tiles_center.png",
    "fence": "floor_wall_damaged.png",
    "apple": "apple.png",
}

ASSETS_DIR_ENV = "FARM_ASSETS_DIR"
"""Environment variable that points the program at another assets directory (used by tests)."""

APPLE_SPRITE_SCALE = 2.2
"""Apple sprite size, as a multiple of the apple radius."""


class MissingAssetError(FileNotFoundError):
    """A required asset file does not exist. The message names the file."""


@dataclass(frozen=True)
class Assets:
    grass: pygame.Surface
    floor_plants: pygame.Surface
    plants: pygame.Surface
    courtyard: pygame.Surface
    fence: pygame.Surface
    """Straight fence segment; its wall band runs along the tile's top edge."""
    apple: pygame.Surface


def assets_dir() -> Path:
    """The assets directory: `$FARM_ASSETS_DIR` if set, else `<repository>/assets`."""
    override = os.environ.get(ASSETS_DIR_ENV)
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[3] / "assets"


def check_assets(directory: Path | None = None) -> Path:
    """Fail with `MissingAssetError` naming the first required file that is missing."""
    directory = directory or assets_dir()
    for filename in REQUIRED_FILES.values():
        path = directory / filename
        if not path.is_file():
            raise MissingAssetError(f"missing asset file: {_display_path(path)}")
    return directory


def load_assets(tile_size: int, apple_radius: float, directory: Path | None = None) -> Assets:
    directory = check_assets(directory)

    def load(name: str) -> pygame.Surface:
        return pygame.image.load(directory / REQUIRED_FILES[name]).convert_alpha()

    def tile(name: str) -> pygame.Surface:
        return pygame.transform.smoothscale(load(name), (tile_size, tile_size))

    return Assets(
        grass=tile("grass"),
        floor_plants=tile("floor_plants"),
        plants=tile("plants"),
        courtyard=tile("courtyard"),
        fence=tile("fence"),
        apple=fit_sprite(load("apple"), APPLE_SPRITE_SCALE * apple_radius),
    )


def fit_sprite(image: pygame.Surface, box: float) -> pygame.Surface:
    """Crop transparent margins, then scale to fit a `box` x `box` square, keeping proportions."""
    cropped = image.subsurface(image.get_bounding_rect()).copy()
    w, h = cropped.get_size()
    factor = box / max(w, h)
    size = (max(1, round(w * factor)), max(1, round(h * factor)))
    return pygame.transform.smoothscale(cropped, size)


def _display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        return str(path)
