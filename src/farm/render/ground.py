"""The lawn and the dirt courtyard, painted from smooth noise so no tile grid shows and nothing
repeats.

Colors come from the grass and dirt art in `assets/`. Each texture is drawn from the
generator it is given, so the same seed always paints the same ground.
"""

from collections.abc import Sequence

import numpy as np
import pygame

Color = tuple[int, int, int]
Layer = tuple[np.ndarray, float, Color]
"""A field, a threshold and a color: the color is painted where the field is above the
threshold."""

EDGE_SOFTNESS = 0.06
"""How far above its threshold a field must be for its color to cover the base fully."""

GRASS = (155, 209, 80)
GRASS_DARK = (145, 201, 73)
GRASS_LIGHT = (162, 214, 87)
TUFTS_AREA = 9000
"""One grass tuft per this many square pixels of lawn."""
OVALS_AREA = 40000
"""One small darker oval per this many square pixels of lawn."""

DIRT = (201, 149, 100)
DIRT_DARK = (192, 140, 92)
DIRT_LIGHT = (209, 158, 110)
DIRT_DOT = (182, 130, 84)
DOTS_AREA = 2500
"""One dot per this many square pixels of dirt."""
PEBBLES = 12
PEBBLE_TOP = (196, 188, 182)
PEBBLE_UNDERSIDE = (150, 136, 124)
PEBBLE_SIZES = ((14, 10), (11, 8), (16, 11))
PEBBLE_MARGIN = 20
"""Pebbles stay at least this far from the patch's edges."""
CORNER_RADIUS = 28
RIM_COLOR = (120, 80, 40, 120)
RIM_WIDTH = 3


def smooth_noise(size: tuple[int, int], scale: float, rng: np.random.Generator) -> np.ndarray:
    """Noise of shape `size` (width, height) with blobs about `scale` pixels across: white
    noise blurred by a Gaussian of sigma `scale` / 2, with zero mean and unit variance. The
    noise wraps around at the edges."""
    w, h = size
    fx = np.fft.fftfreq(w)[:, None]
    fy = np.fft.rfftfreq(h)[None, :]
    blur = np.exp(-2 * (np.pi * scale / 2) ** 2 * (fx**2 + fy**2))
    field = np.fft.irfft2(np.fft.rfft2(rng.standard_normal((w, h))) * blur, s=(w, h))
    return (field - field.mean()) / field.std()


def patch_field(size: tuple[int, int], scale: float, detail: float, rng) -> np.ndarray:
    """Large blobs with smaller ones on their edges, with unit variance."""
    field = smooth_noise(size, scale, rng) + 0.4 * smooth_noise(size, detail, rng)
    return field / field.std()


def paint(size: tuple[int, int], base: Color, layers: Sequence[Layer]) -> pygame.Surface:
    """A surface of `base` with each layer's color blended in, in order, where its field is
    above its threshold; the edges of each patch are soft."""
    image = np.empty((*size, 3), dtype=np.float32)
    image[:] = base
    for field, threshold, color in layers:
        weight = np.clip((field - threshold) / EDGE_SOFTNESS, 0, 1)[:, :, None]
        image = image * (1 - weight) + np.array(color, dtype=np.float32) * weight
    return pygame.surfarray.make_surface(image.round().astype(np.uint8))


def scatter(
    surface: pygame.Surface,
    sprites: Sequence[pygame.Surface],
    count: int,
    rng: np.random.Generator,
    margin: float = 0,
) -> None:
    """Blit `count` sprites, each picked at random and mirrored half the time, centered on
    random points at least `margin` from the edges."""
    w, h = surface.get_size()
    for _ in range(count):
        x, y = rng.uniform(margin, w - margin), rng.uniform(margin, h - margin)
        sprite = sprites[rng.integers(len(sprites))]
        if rng.random() < 0.5:
            sprite = pygame.transform.flip(sprite, True, False)
        surface.blit(sprite, sprite.get_rect(center=(round(x), round(y))))


def lawn(
    size: tuple[int, int], rng: np.random.Generator, tufts: Sequence[pygame.Surface]
) -> pygame.Surface:
    """Grass: soft darker and lighter patches, tufts and small darker ovals."""
    w, h = size
    patches = patch_field(size, 85, 30, rng)
    light = smooth_noise(size, 60, rng)
    surface = paint(size, GRASS, [(patches, 1.0, GRASS_DARK), (-light, 1.7, GRASS_LIGHT)])
    scatter(surface, tufts, w * h // TUFTS_AREA, rng)
    for _ in range(w * h // OVALS_AREA):
        ow, oh = rng.integers(14, 30), rng.integers(8, 16)
        pygame.draw.ellipse(surface, GRASS_DARK, (rng.integers(0, w), rng.integers(0, h), ow, oh))
    return surface


def dirt(size: tuple[int, int], rng: np.random.Generator) -> pygame.Surface:
    """A dirt patch with rounded corners, transparent outside them: soft darker and lighter
    patches, dots, pebbles and a thin darker rim."""
    w, h = size
    patches = patch_field(size, 70, 25, rng)
    light = smooth_noise(size, 45, rng)
    surface = paint(size, DIRT, [(patches, 0.7, DIRT_DARK), (-light, 1.5, DIRT_LIGHT)])
    for _ in range(w * h // DOTS_AREA):
        ow, oh = rng.integers(5, 13), rng.integers(4, 9)
        pygame.draw.ellipse(surface, DIRT_DOT, (rng.integers(0, w), rng.integers(0, h), ow, oh))
    scatter(surface, [pebble(pw, ph) for pw, ph in PEBBLE_SIZES], PEBBLES, rng, PEBBLE_MARGIN)

    patch = surface.convert_alpha()
    rounded = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.rect(rounded, (255, 255, 255, 255), rounded.get_rect(), border_radius=CORNER_RADIUS)
    patch.blit(rounded, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    rounded.fill((0, 0, 0, 0))
    pygame.draw.rect(rounded, RIM_COLOR, rounded.get_rect(), RIM_WIDTH, CORNER_RADIUS)
    patch.blit(rounded, (0, 0))
    return patch


def pebble(width: int, height: int) -> pygame.Surface:
    """A light gray top over a darker underside 2 pixels lower."""
    surface = pygame.Surface((width, height + 2), pygame.SRCALPHA)
    pygame.draw.ellipse(surface, PEBBLE_UNDERSIDE, (0, 2, width, height))
    pygame.draw.ellipse(surface, PEBBLE_TOP, (0, 0, width, height))
    return surface
