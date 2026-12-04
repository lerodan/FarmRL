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
assert len(result) == 120 and result.end_tick <= 5400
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


REPLAYS = """
import sys
from pathlib import Path

from farm import replay
from farm.config import CritterConfig, EvolutionConfig, FarmConfig, RoundConfig
from farm.evolution import train
from farm.runs import load_run

config = FarmConfig(
    critters=CritterConfig(per_species=5),
    round=RoundConfig(max_ticks=50),
    evolution=EvolutionConfig(elites=2, parents=4),
)
train(config, 2, 0, Path(sys.argv[1]) / "run", "run", report=lambda line: None)
run = load_run(Path(sys.argv[1]) / "run")
replays = [
    replay.empty(config, 0),
    replay.random_brains(config, 0),
    replay.generation(run, 0),
    replay.generation(run, "last"),
    replay.level(run, "ok"),
    replay.best_mix(run),
]
for r in replays:
    world = r.new_world()
    for _ in range(20):
        if not world.round_over:
            world.step()
    if world.critters is not None:
        world.sensed_targets(replay.highlight_row(world, r, 0) or 0)
loaded = sorted(name for name in sys.modules if name.startswith(("pygame", "farm.render")))
assert not loaded, f"replays loaded: {loaded}"
print("ok", len(replays))
"""


def test_replays_without_pygame(tmp_path):
    result = subprocess.run(
        [sys.executable, "-c", REPLAYS, str(tmp_path)], capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok 6"
