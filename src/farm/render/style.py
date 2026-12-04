"""Colors and the star sprite that the frame and the brain view share.

The brain view marks each sensor with the color of its line in the field, the energy input
with the color of the energy gauge, and an elite with the same star as over its head.
"""

import math

import pygame

GAUGE_EMPTY = (215, 48, 39)
GAUGE_HALF = (250, 200, 50)
GAUGE_FULL = (40, 170, 70)

STAR_COLOR = (255, 205, 40)
STAR_OUTLINE = (90, 60, 0)

LINE_COLORS = {
    "apple": (225, 50, 50),
    "fox_1": (255, 140, 0),
    "fox_2": (255, 140, 0),
    "fence": (70, 70, 70),
    "neighbor": (60, 200, 255),
}
"""Sensor line colors by target kind: the two foxes share one color."""


def gauge_color(fraction: float) -> tuple[int, int, int]:
    """Red when empty, yellow at half, green when full."""
    f = min(max(fraction, 0.0), 1.0)
    low, high, t = (
        (GAUGE_EMPTY, GAUGE_HALF, 2 * f) if f < 0.5 else (GAUGE_HALF, GAUGE_FULL, 2 * f - 1)
    )
    return tuple(round(a + (b - a) * t) for a, b in zip(low, high, strict=True))


def make_star(size: int) -> pygame.Surface:
    """A five-pointed gold star with a dark outline, `size` pixels wide, on a clear surface."""
    star = pygame.Surface((size, size), pygame.SRCALPHA)
    center, outer = size / 2, size / 2 - 0.5
    inner = outer * 0.45
    points = []
    for k in range(10):
        r = outer if k % 2 == 0 else inner
        angle = -math.pi / 2 + k * math.pi / 5  # first point straight up
        points.append((center + r * math.cos(angle), center + 0.5 + r * math.sin(angle)))
    pygame.draw.polygon(star, STAR_COLOR, points)
    pygame.draw.polygon(star, STAR_OUTLINE, points, 1)
    return star
