import os

import pytest


@pytest.fixture(scope="session")
def pygame_display():
    """A dummy pygame display, enough to load and convert images without a window."""
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    import pygame

    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))
    yield pygame
    pygame.quit()
