import subprocess
import sys

SCRIPT = """
import sys
import farm.sim
from farm.config import FarmConfig
from farm.sim.critters import random_population
from farm.sim.world import World

config = FarmConfig()
world = World(config, seed=1, genomes=random_population(config, 1))
assert world.critters.count == 120
for _ in range(100):
    world.step()

from farm.sim.round import play_round

result = play_round(config, seed=1, genomes=random_population(config, 1))
assert len(result) == 120 and result.end_tick <= 2700
loaded = sorted(name for name in sys.modules if name.startswith("pygame"))
assert not loaded, f"pygame was imported: {loaded}"
print("ok", world.tick)
"""


def test_simulating_without_pygame():
    # A fresh interpreter: this test process may already have imported pygame.
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT], capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok 100"
