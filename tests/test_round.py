import numpy as np
import pytest

from farm.config import (
    CritterConfig,
    FarmConfig,
    FoxConfig,
    RoundConfig,
    SpeciesConfig,
)
from farm.sim.critters import DeathCause, random_population
from farm.sim.round import Outcome, play_round, round_result
from farm.sim.world import EndReason, RoundOverError, World
from tests.test_critters import NO_APPLES, SATURATED, constant_genomes

NO_FOXES = FoxConfig(count=0)


def still_world(per_species: int, round_config: RoundConfig | None = None, species=None):
    """Critters that stand still in a farm with no apples and no foxes."""
    round_config = round_config or RoundConfig()
    critters = CritterConfig(per_species=per_species)
    if species is not None:
        critters = CritterConfig(per_species=per_species, species=species)
    config = FarmConfig(critters=critters, apples=NO_APPLES, foxes=NO_FOXES, round=round_config)
    return World(config, seed=0, genomes=constant_genomes(config, throttle=-SATURATED))


def kill(world: World, *rows: int) -> None:
    world.critters.kill(np.array(rows), world.tick, DeathCause.STARVED)


# --- 4.1 end of the round ---


def test_one_species_still_has_three():
    world = still_world(per_species=3)
    kill(world, 0, 3)  # one bird, one rabbit: 2 birds, 2 rabbits and 3 mice alive
    world.step()
    assert not world.round_over
    assert world.end_tick is None and world.end_reason is None


def test_every_species_down_to_two():
    world = still_world(per_species=3)
    kill(world, 0, 3)
    world.critters.energy[6] = 812  # the third-to-last mouse starves at tick 812
    while not world.round_over:
        world.step()
    assert world.critters.record(6).death_tick == 812
    assert world.end_tick == world.tick == 812
    assert world.end_reason is EndReason.FEW_LEFT


def test_a_species_dying_out_does_not_end_the_round():
    world = still_world(per_species=10)
    kill(world, *range(10))  # every bird
    world.step()
    assert not world.round_over


def test_small_populations():
    world = still_world(per_species=2)
    assert world.round_over
    assert (world.end_tick, world.end_reason) == (0, EndReason.FEW_LEFT)


def test_the_empty_farm_never_ends():
    world = World(FarmConfig(), seed=0)
    for _ in range(3000):
        world.step()
    assert not world.round_over
    assert world.end_tick is None


def immortal(species: SpeciesConfig) -> SpeciesConfig:
    return SpeciesConfig(species.name, species.sprite, species.speed, 1.0, 1000.0)


def test_reaching_the_cap():
    species = tuple(immortal(s) for s in FarmConfig().critters.species)
    world = still_world(per_species=3, species=species)
    while not world.round_over:
        world.step()
    assert world.critters.alive.all()
    assert world.end_tick == world.tick == 2700
    assert world.end_reason is EndReason.TICK_CAP


def test_few_left_wins_over_the_cap():
    world = still_world(per_species=3, round_config=RoundConfig(max_ticks=1))
    kill(world, 0, 3, 6)
    world.step()
    assert (world.end_tick, world.end_reason) == (1, EndReason.FEW_LEFT)


def test_stepping_a_finished_round():
    world = still_world(per_species=3, round_config=RoundConfig(max_ticks=5))
    for _ in range(5):
        world.step()
    assert world.round_over
    pos, energy = world.critters.pos.copy(), world.critters.energy.copy()

    with pytest.raises(RoundOverError, match="round is over.*tick 5"):
        world.step()
    assert world.tick == 5
    assert np.array_equal(world.critters.pos, pos)
    assert np.array_equal(world.critters.energy, energy)


def test_end_reason_text():
    assert EndReason.FEW_LEFT.text == "few critters left"
    assert EndReason.TICK_CAP.text == "tick cap"


# --- 4.2 round results ---


def test_results_of_a_finished_round():
    species = tuple(immortal(s) for s in FarmConfig().critters.species)
    world = still_world(per_species=3, round_config=RoundConfig(max_ticks=1400), species=species)
    world.critters.energy[6] = 525  # this mouse starves at tick 525
    world.critters.apples_eaten[8] = 4
    for _ in range(350):
        world.step()
    world.critters.kill(np.array([0]), 350, DeathCause.CAUGHT)  # a bird caught at tick 350
    while not world.round_over:
        world.step()
    result = round_result(world)

    assert (result.end_tick, result.end_reason) == (1400, EndReason.TICK_CAP)
    assert len(result) == 9
    assert (result.ticks_alive[0], result.outcome[0]) == (350, Outcome.CAUGHT)
    assert (result.ticks_alive[6], result.outcome[6]) == (525, Outcome.STARVED)
    assert (result.ticks_alive[8], result.outcome[8]) == (1400, Outcome.SURVIVED)
    assert result.apples_eaten.tolist() == [0] * 8 + [4]


def test_results_in_genome_order():
    config = FarmConfig()
    genomes = random_population(config, 3)
    result = play_round(config, seed=3, genomes=genomes)
    world = World(config, seed=3, genomes=genomes)
    assert len(result) == 120
    assert result.names == ("bird", "rabbit", "mouse")
    assert result.species.tolist() == [0] * 40 + [1] * 40 + [2] * 40
    assert result.of_species("bird") == slice(0, 40)
    assert result.of_species("rabbit") == slice(40, 80)
    assert result.of_species("mouse") == slice(80, 120)
    assert np.array_equal(world.critters.genomes[result.of_species("rabbit")], genomes["rabbit"])


def test_outcomes_match_death_causes():
    assert [int(o) for o in Outcome] == [DeathCause.NONE, DeathCause.STARVED, DeathCause.CAUGHT]


def test_an_unfinished_round_has_no_results():
    with pytest.raises(ValueError, match="round is over"):
        round_result(still_world(per_species=3))
    with pytest.raises(ValueError, match="critters"):
        round_result(World(FarmConfig(), seed=0))


def test_results_are_copies():
    world = still_world(per_species=2)  # over at tick 0
    result = round_result(world)
    result.apples_eaten[0] = 7
    assert world.critters.apples_eaten[0] == 0


def test_a_generation_0_round():
    config = FarmConfig()
    result = play_round(config, seed=0, genomes=random_population(config, 0))
    assert 0 < result.end_tick <= 2700
    assert len(result) == 120
    assert np.all(result.ticks_alive <= result.end_tick)
    survived = result.outcome == Outcome.SURVIVED
    assert np.all(result.ticks_alive[survived] == result.end_tick)
