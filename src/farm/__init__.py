"""Farm: a neuroevolution POC where critters learn to forage and flee foxes."""

import os

# Silence pygame's import banner; must be set before pygame is first imported, which any
# module of the package may do (`farm.render`, `farm.record`).
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
