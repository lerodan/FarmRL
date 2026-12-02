import pytest

from farm.config import (
    AppleConfig,
    ConfigError,
    CritterConfig,
    FarmConfig,
    FoxConfig,
    RoundConfig,
    SpeciesConfig,
    WorldConfig,
    spawn_grid,
)


def test_defaults_match_prd_section_4():
    config = FarmConfig()

    assert (config.world.width, config.world.height) == (2150, 1200)
    assert config.world.tile_size == 50
    assert (config.world.cols, config.world.rows) == (43, 24)
    assert config.world.ticks_per_second == 30
    assert (config.world.courtyard_cols, config.world.courtyard_rows) == (11, 8)
    assert config.apples.initial_count == 70
    assert config.apples.spawn_interval_ticks == 4
    assert config.apples.max_count == 110
    assert config.apples.radius == 10.0


def test_width_not_multiple_of_tile_size_is_rejected():
    with pytest.raises(ConfigError, match=r"world\.width"):
        WorldConfig(width=1610)


def test_courtyard_that_does_not_fit_is_rejected():
    with pytest.raises(ConfigError, match=r"courtyard.*50 x 8"):
        WorldConfig(courtyard_cols=50)


def test_initial_apples_above_cap_are_rejected():
    with pytest.raises(ConfigError, match=r"apples\.initial_count"):
        AppleConfig(initial_count=120, max_count=110)


def test_config_is_immutable():
    config = FarmConfig()
    with pytest.raises(AttributeError):
        config.world.width = 800  # type: ignore[misc]


# --- critters: three species ---


def test_default_species():
    critters = FarmConfig().critters

    table = {
        s.name: (s.sprite, s.speed, s.energy_per_apple_s, s.max_energy_s) for s in critters.species
    }
    assert table == {
        "bird": ("bird.png", 8.0, 4.0, 10.0),
        "rabbit": ("rabbit.png", 6.75, 8.0, 20.0),
        "mouse": ("mouse.png", 5.75, 15.0, 35.0),
    }
    assert critters.names == ("bird", "rabbit", "mouse")
    assert critters.per_species == 40
    assert critters.count == 120
    assert critters.radius == 14.0
    assert critters.max_turn == 0.2


def test_default_brain():
    brain = FarmConfig().brain
    assert brain.hidden == 16
    assert brain.init_std == 0.5


def test_species_with_zero_speed_is_rejected():
    with pytest.raises(ConfigError, match=r"critters\.species\[rabbit\]\.speed"):
        SpeciesConfig("rabbit", "rabbit.png", speed=0, energy_per_apple_s=8, max_energy_s=20)


def test_duplicate_species_names_are_rejected():
    bird = FarmConfig().critters.species[0]
    with pytest.raises(ConfigError, match=r"critters\.species.*unique"):
        CritterConfig(species=(bird, bird))


# --- critters: fitting in the courtyard ---


def test_default_spawn_grid():
    config = FarmConfig()
    assert config.courtyard_size == (550, 400)
    assert spawn_grid(550, 400, 120) == (13, 10)


def test_too_many_critters_for_the_courtyard():
    with pytest.raises(ConfigError, match="critters do not fit in the courtyard"):
        FarmConfig(critters=CritterConfig(per_species=400))


# --- foxes and the round ---


def test_default_foxes():
    config = FarmConfig()
    foxes = config.foxes

    assert foxes.count == 4
    assert foxes.radius == 20.0
    assert foxes.speed == 5.0
    assert foxes.grace_s == 3.0
    assert foxes.rest_s == 1.0
    assert config.fox_grace_ticks == 90
    assert config.fox_rest_ticks == 30


def test_default_round():
    round_config = FarmConfig().round
    assert round_config.max_ticks == 2700
    assert round_config.end_alive == 2


def test_zero_foxes_are_allowed():
    assert FoxConfig(count=0).count == 0


def test_fox_with_zero_speed_is_rejected():
    with pytest.raises(ConfigError, match=r"foxes\.speed"):
        FoxConfig(speed=0)


def test_negative_end_threshold_is_rejected():
    with pytest.raises(ConfigError, match=r"round\.end_alive"):
        RoundConfig(end_alive=-1)


def test_fox_that_does_not_fit_is_rejected():
    with pytest.raises(ConfigError, match=r"foxes\.radius"):
        FarmConfig(foxes=FoxConfig(radius=600))
