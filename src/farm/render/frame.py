"""Draw one full-resolution frame of the world.

The window, snapshots and (in S8) the video recorder all use this, so they show the
same pixels.
"""

import numpy as np
import pygame

from farm.config import FarmConfig
from farm.render.assets import Assets
from farm.render.background import render_background
from farm.sim.layout import FarmLayout
from farm.sim.world import World

HUD_TOP = 3
"""The HUD sits centered in the strip above the top wall, so it hides no corner opening."""
HUD_PADDING = 6
HUD_BACKGROUND = (20, 20, 20, 170)
HUD_TEXT_COLOR = (245, 245, 245)


def hud_text(tick: int, seconds: float, apple_count: int, apple_cap: int) -> str:
    return f"tick {tick} · {seconds:.1f} s · apples {apple_count}/{apple_cap}"


class FrameRenderer:
    """Holds the pre-rendered background and draws frames on top of it."""

    def __init__(self, config: FarmConfig, layout: FarmLayout, assets: Assets) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.assets = assets
        self.background = render_background(layout, assets, config.render)
        self.frame = self.background.copy()
        self.font = pygame.font.Font(None, config.render.hud_font_size)

    def render(self, world: World) -> pygame.Surface:
        """Draw the world at its current tick. The returned surface is reused by the next call."""
        self.frame.blit(self.background, (0, 0))
        draw_apples(self.frame, world.apple_positions(), self.assets.apple)
        text = hud_text(world.tick, world.seconds, world.apple_count, world.config.apples.max_count)
        draw_hud(self.frame, self.font, text)
        return self.frame


def draw_apples(
    surface: pygame.Surface, positions: np.ndarray, sprite: pygame.Surface
) -> list[pygame.Rect]:
    """Draw one apple sprite centered on each position; return the rectangles drawn."""
    rects = [sprite.get_rect(center=(round(x), round(y))) for x, y in positions]
    surface.blits([(sprite, rect) for rect in rects], doreturn=False)
    return rects


def draw_hud(surface: pygame.Surface, font: pygame.font.Font, text: str) -> None:
    label = font.render(text, True, HUD_TEXT_COLOR)
    box = pygame.Surface(
        (label.get_width() + 2 * HUD_PADDING, label.get_height() + 2 * HUD_PADDING),
        pygame.SRCALPHA,
    )
    box.fill(HUD_BACKGROUND)
    box.blit(label, (HUD_PADDING, HUD_PADDING))
    surface.blit(box, box.get_rect(midtop=(surface.get_width() // 2, HUD_TOP)))
