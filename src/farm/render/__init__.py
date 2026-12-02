"""Rendering with pygame. Reads simulation state and never changes it."""

import os

# Silence pygame's import banner; must be set before pygame is first imported.
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
