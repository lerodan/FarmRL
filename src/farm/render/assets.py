"""Load the images in `assets/`, crop the farm's parts out of the art, and scale them to
world sizes.

Loading needs an initialized pygame display (a dummy one is fine), because images are
converted to the display's pixel format.
"""

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pygame

from farm.config import FarmConfig

# Logical name -> file in the assets directory. Critter sprites come from the species
# configuration; see `required_files`. `dirt.png` is not loaded: the courtyard's colors were
# taken from it (see `farm.render.ground`).
REQUIRED_FILES = {
    "grass": "grass.png",
    "fence": "fence.png",
    "gate": "gate.png",
    "apple": "apple.png",
    "fox": "fox.png",
}

# Boxes are (left, top, width, height) in source pixels, measured on the art; positions
# inside a box are counted from its left edge.
FENCE_BOX = (79, 453, 1094, 519)
"""One fence segment in `fence.png`: a post at each end and two rails."""
FENCE_POSTS = (126, 965)
"""The centers of the segment's two posts, within `FENCE_BOX`."""
FENCE_HALF_POST = 126
"""Half a post's width, within `FENCE_BOX`."""
FENCE_HEIGHT = 44
"""The fence segment's height on the farm, in pixels (93 x 44)."""

GATE_BOX = (38, 461, 1179, 439)
"""The gate in `gate.png`: two posts with rail stubs, and the two leaves between them."""
GATE_HINGES = (232, 948)
"""Where each leaf meets its post, within `GATE_BOX`."""
GATE_SEAM = 590
"""Where the two leaves meet, within `GATE_BOX`."""
GATE_HEIGHT = 56
"""The gate's height on the farm (150 x 56, three tiles wide). Its posts stand a little
taller than the fence's."""

TUFT_BOXES = ((818, 148, 152, 98), (180, 425, 135, 95), (712, 525, 135, 92))
"""Three grass tufts in `grass.png`."""
TUFT_COLOR = (119, 182, 48)
"""The blades' color, from the dark blades of the art."""
TUFT_WIDTHS = (17, 21)
"""Each tuft is scaled to each of these widths: six tuft sprites."""

ASSETS_DIR_ENV = "FARM_ASSETS_DIR"
"""Environment variable that points the program at another assets directory (used by tests)."""

APPLE_SPRITE_SCALE = 2.2
"""Apple sprite size, as a multiple of the apple radius."""


class MissingAssetError(FileNotFoundError):
    """A required asset file does not exist. The message names the file."""


@dataclass(frozen=True)
class Assets:
    tufts: tuple[pygame.Surface, ...]
    """Grass tufts for the lawn, in one color, of two sizes."""
    fence: pygame.Surface
    """One horizontal fence segment, posts at both ends, `FENCE_HEIGHT` tall."""
    gate: pygame.Surface
    """The closed gate, `GATE_HEIGHT` tall; `farm.render.gate` splits it at the hinges."""
    apple: pygame.Surface
    critters: tuple[pygame.Surface, ...]
    """One sprite per species, in the order of the configuration, fitted to the body size."""
    fox: pygame.Surface
    """Fitted to the fox body size."""


def required_files(config: FarmConfig) -> list[str]:
    """Every file the renderer needs: the farm's art, the apple, the fox, and each species'
    sprite."""
    return [*REQUIRED_FILES.values(), *(species.sprite for species in config.critters.species)]


def assets_dir() -> Path:
    """The assets directory: `$FARM_ASSETS_DIR` if set, else `<repository>/assets`."""
    override = os.environ.get(ASSETS_DIR_ENV)
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[3] / "assets"


def check_assets(config: FarmConfig, directory: Path | None = None) -> Path:
    """Fail with `MissingAssetError` naming the first required file that is missing."""
    directory = directory or assets_dir()
    for filename in required_files(config):
        path = directory / filename
        if not path.is_file():
            raise MissingAssetError(f"missing asset file: {_display_path(path)}")
    return directory


def load_assets(config: FarmConfig, directory: Path | None = None) -> Assets:
    directory = check_assets(config, directory)

    def load_file(filename: str) -> pygame.Surface:
        return pygame.image.load(directory / filename).convert_alpha()

    def load(name: str) -> pygame.Surface:
        return load_file(REQUIRED_FILES[name])

    def crop(name: str, box: tuple[int, int, int, int]) -> pygame.Surface:
        return load(name).subsurface(pygame.Rect(box)).copy()

    grass = load("grass")
    tufts = [only_the_blades(grass.subsurface(pygame.Rect(box)).copy()) for box in TUFT_BOXES]
    body = 2 * config.critters.radius

    return Assets(
        tufts=tuple(scale_to_width(tuft, width) for tuft in tufts for width in TUFT_WIDTHS),
        fence=scale_to_height(crop("fence", FENCE_BOX), FENCE_HEIGHT),
        gate=scale_to_height(crop("gate", GATE_BOX), GATE_HEIGHT),
        apple=fit_sprite(load("apple"), APPLE_SPRITE_SCALE * config.apples.radius),
        critters=tuple(fit_sprite(load_file(s.sprite), body) for s in config.critters.species),
        fox=fit_sprite(load("fox"), 2 * config.foxes.radius),
    )


def scale_to_height(image: pygame.Surface, height: int) -> pygame.Surface:
    w, h = image.get_size()
    return pygame.transform.smoothscale(image, (round(w * height / h), height))


def scale_to_width(image: pygame.Surface, width: int) -> pygame.Surface:
    w, h = image.get_size()
    return pygame.transform.smoothscale(image, (width, round(h * width / w)))


def only_the_blades(crop: pygame.Surface) -> pygame.Surface:
    """A tuft cut from the grass art: `TUFT_COLOR` where the crop is as dark as a blade, fading
    to clear on the lighter ground around it."""
    lum = pygame.surfarray.array3d(crop).astype(np.float32).mean(axis=2)
    ground, blade = np.percentile(lum, 90), np.percentile(lum, 3)
    alpha = np.clip((ground - 4 - lum) / (ground - 4 - blade) * 1.3, 0, 1)
    tuft = pygame.Surface(crop.get_size(), pygame.SRCALPHA)
    pygame.surfarray.pixels3d(tuft)[:] = TUFT_COLOR
    pygame.surfarray.pixels_alpha(tuft)[:] = (alpha * 255).astype(np.uint8)
    return tuft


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
