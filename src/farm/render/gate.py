"""The gate in the middle of the bottom fence, and when it opens.

The gate opens just before each fox arrives in it, stays open while the fox walks in, and
closes after it. Its state depends only on the tick and on when foxes arrive
(`farm.sim.foxes.arrival_ticks`), so the window, a snapshot and a video show the same gate at
the same tick. It is drawn from the one gate image: the posts go into the background, and each
leaf narrows toward its hinge as it opens, as a door seen from the front does when it swings.
"""

from collections.abc import Iterable
from dataclasses import dataclass

import pygame

from farm.config import FarmConfig
from farm.render.assets import GATE_BOX, GATE_HINGES, GATE_SEAM
from farm.sim.foxes import arrival_ticks

OPEN_BEFORE = 12
"""The gate is fully open from this many ticks before a fox arrives..."""
OPEN_AFTER = 20
"""...to this many ticks after."""
SWING = 12
"""Ticks the gate takes to open or close."""

NARROWEST = 0.18
"""A fully open leaf's width, as a fraction of a closed one's."""
SHADE = 0.3
"""How much a fully open leaf darkens, turned away from the light."""
STATES = 13
"""How many leaf states are drawn in advance, from closed to open: one per tick of a swing."""


def gate_openness(tick: int, arrivals: Iterable[int]) -> float:
    """How open the gate is at `tick`, from 0 (closed) to 1 (open), given the ticks at which
    foxes arrive in it."""
    openness = 0.0
    for arrival in arrivals:
        if tick < arrival - OPEN_BEFORE:
            distance = arrival - OPEN_BEFORE - tick
        elif tick > arrival + OPEN_AFTER:
            distance = tick - arrival - OPEN_AFTER
        else:
            return 1.0
        openness = max(openness, 1 - distance / SWING)
    return openness


def gate_arrivals(config: FarmConfig, tick: int) -> list[int]:
    """The arrivals at the gate that can open it at `tick`: none with the corner openings."""
    if config.foxes.entry != "gate":
        return []
    return arrival_ticks(config, tick - OPEN_AFTER - SWING, tick + OPEN_BEFORE + SWING + 1)


@dataclass(frozen=True)
class GateParts:
    """The gate image split at the hinges and the seam, in the gate's own pixels."""

    posts: pygame.Surface
    """The whole gate with the leaves cleared: the posts and their rail stubs."""
    left: pygame.Surface
    """The left leaf, from its hinge to the seam."""
    right: pygame.Surface
    """The right leaf, from the seam to its hinge."""
    hinges: tuple[int, int]
    """Where each leaf meets its post."""


def split_gate(gate: pygame.Surface) -> GateParts:
    scale = gate.get_width() / GATE_BOX[2]
    left_hinge, right_hinge = (round(x * scale) for x in GATE_HINGES)
    seam = round(GATE_SEAM * scale)
    height = gate.get_height()
    posts = gate.copy()
    posts.fill((0, 0, 0, 0), (left_hinge, 0, right_hinge - left_hinge, height))
    left = gate.subsurface((left_hinge, 0, seam - left_hinge, height)).copy()
    right = gate.subsurface((seam, 0, right_hinge - seam, height)).copy()
    return GateParts(posts, left, right, (left_hinge, right_hinge))


class GateLeaves:
    """The gate's two leaves, drawn in advance for `STATES` openings from closed to open."""

    def __init__(self, gate: pygame.Surface, shade: float = 1.0) -> None:
        """`shade` darkens every state, to match the background's vignette at the gate."""
        parts = split_gate(gate)
        self.hinges = parts.hinges
        openings = [k / (STATES - 1) for k in range(STATES)]
        self.states = [
            (_swung(parts.left, p, shade), _swung(parts.right, p, shade)) for p in openings
        ]
        """(left leaf, right leaf) for each state, from closed to open."""

    def draw(
        self, surface: pygame.Surface, gate: pygame.Rect, openness: float
    ) -> list[pygame.Rect]:
        """Draw both leaves of the gate at `gate`, nearly `openness` open, each against its
        hinge; return the rectangles drawn."""
        left, right = self.states[round(min(max(openness, 0.0), 1.0) * (STATES - 1))]
        left_rect = left.get_rect(topleft=(gate.left + self.hinges[0], gate.top))
        right_rect = right.get_rect(topright=(gate.left + self.hinges[1], gate.top))
        surface.blit(left, left_rect)
        surface.blit(right, right_rect)
        return [left_rect, right_rect]


def _swung(leaf: pygame.Surface, openness: float, shade: float) -> pygame.Surface:
    width = max(1, round(leaf.get_width() * (1 - (1 - NARROWEST) * openness)))
    swung = pygame.transform.smoothscale(leaf, (width, leaf.get_height()))
    level = round(255 * shade * (1 - SHADE * openness))
    swung.fill((level, level, level), special_flags=pygame.BLEND_RGB_MULT)
    return swung
