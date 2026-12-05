import json

import pytest

from farm.config import (
    AppleConfig,
    ConfigError,
    CritterConfig,
    EvolutionConfig,
    FarmConfig,
    FoxConfig,
    RoundConfig,
    SpeciesConfig,
    WorldConfig,
    spawn_grid,
    with_overrides,
)


def test_defaults_match_prd_section_4():
    config = FarmConfig()

    assert (config.world.width, config.world.height) == (2150, 1200)
    assert config.world.tile_size == 50
    assert (config.world.cols, config.world.rows) == (43, 24)
    assert config.world.ticks_per_second == 30
    assert (config.world.courtyard_cols, config.world.courtyard_rows) == (11, 8)
    assert config.apples.initial_count == 70
    assert config.apples.spawn_interval_ticks == 1
    assert config.apples.max_count == 200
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
        "bird": ("bird.png", 8.0, 6.0, 15.0),
        "rabbit": ("rabbit.png", 6.75, 8.0, 20.0),
        "mouse": ("mouse.png", 6.25, 15.0, 35.0),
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
    with pytest.raises(ConfigError, match=r"critters\.species\.rabbit\.speed"):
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
    assert foxes.speed == 4.5
    assert foxes.grace_s == 3.0
    assert foxes.rest_s == 1.0
    assert foxes.new_fox_every_s == 20.0
    assert foxes.entry == "gate"
    assert foxes.entry_gap_s == 1.0
    assert config.fox_grace_ticks == 90
    assert config.fox_rest_ticks == 30
    assert config.entry_gap_ticks == 30


def test_default_round():
    round_config = FarmConfig().round
    assert round_config.max_ticks == 5400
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


# --- evolution ---


def test_default_evolution():
    evolution = FarmConfig().evolution
    assert (evolution.elites, evolution.parents) == (2, 8)
    assert (evolution.mutation_rate, evolution.mutation_std) == (0.1, 0.2)
    assert evolution.rounds_per_generation == 1
    params = evolution.genetic_params()
    assert (params.elites, params.parents, params.mutation_rate, params.mutation_std) == (
        2,
        8,
        0.1,
        0.2,
    )


def test_parent_pool_of_one_is_rejected():
    with pytest.raises(ConfigError, match=r"evolution\.parents"):
        EvolutionConfig(parents=1)


def test_zero_rounds_per_generation_are_rejected():
    with pytest.raises(ConfigError, match=r"evolution\.rounds_per_generation"):
        EvolutionConfig(rounds_per_generation=0)


def test_parent_pool_larger_than_the_population_is_rejected_for_training():
    too_small = FarmConfig(critters=CritterConfig(per_species=4))  # fine to simulate
    with pytest.raises(ConfigError, match=r"evolution\.parents.*critters\.per_species \(4\)"):
        too_small.check_trainable()
    small = FarmConfig(
        critters=CritterConfig(per_species=4), evolution=EvolutionConfig(elites=1, parents=4)
    )
    small.check_trainable()
    FarmConfig().check_trainable()


# --- saving and loading ---


def json_round_trip(config: FarmConfig) -> FarmConfig:
    return FarmConfig.from_dict(json.loads(json.dumps(config.to_dict())))


def test_saving_and_loading():
    config = FarmConfig(
        foxes=FoxConfig(count=3),
        apples=AppleConfig(max_count=90),
        evolution=EvolutionConfig(rounds_per_generation=2),
    )
    loaded = json_round_trip(config)
    assert loaded == config
    assert loaded.critters.species == config.critters.species
    assert isinstance(loaded.critters.species, tuple)


def test_the_default_configuration_round_trips():
    assert json_round_trip(FarmConfig()) == FarmConfig()


def test_loading_an_invalid_value():
    data = FarmConfig().to_dict()
    data["foxes"]["speed"] = 0
    with pytest.raises(ConfigError, match=r"foxes\.speed"):
        FarmConfig.from_dict(data)


@pytest.mark.parametrize(
    ("path", "name"),
    [(("foxes", "sped"), r"foxes\.sped"), (("weather",), "weather")],
)
def test_loading_an_unknown_key(path, name):
    data = FarmConfig().to_dict()
    if len(path) == 2:
        data[path[0]][path[1]] = 1
    else:
        data[path[0]] = {}
    with pytest.raises(ConfigError, match=f"{name}: unknown parameter"):
        FarmConfig.from_dict(data)


def test_unknown_species_key():
    data = FarmConfig().to_dict()
    data["critters"]["species"][0]["wings"] = 2
    with pytest.raises(ConfigError, match=r"critters\.species\.wings"):
        FarmConfig.from_dict(data)


def test_a_missing_key_takes_its_default():
    data = FarmConfig(foxes=FoxConfig(count=3)).to_dict()
    del data["evolution"]
    del data["foxes"]["speed"]
    loaded = FarmConfig.from_dict(data)
    assert loaded.evolution == EvolutionConfig()
    assert loaded.foxes == FoxConfig(count=3)


# --- S6: overrides (`farm train --set`) ---


def test_two_overrides():
    config = with_overrides(
        FarmConfig(), {"foxes.count": "3", "critters.species.mouse.max_energy_s": "20"}
    )
    assert config.foxes == FoxConfig(count=3)
    mouse = config.critters.species[2]
    assert (mouse.name, mouse.max_energy_s, mouse.speed) == ("mouse", 20.0, 6.25)
    expected = FarmConfig().to_dict()
    expected["foxes"]["count"] = 3
    expected["critters"]["species"][2]["max_energy_s"] = 20.0
    assert config.to_dict() == expected


def test_no_overrides():
    assert with_overrides(FarmConfig(), {}) == FarmConfig()


def test_overrides_start_from_the_given_configuration():
    base = FarmConfig(foxes=FoxConfig(count=2, speed=4.0))
    assert with_overrides(base, {"foxes.count": "1"}).foxes == FoxConfig(count=1, speed=4.0)


def test_values_take_the_parameter_type():
    config = with_overrides(FarmConfig(), {"foxes.speed": "4", "round.max_ticks": "5400"})
    assert config.foxes.speed == 4.0 and isinstance(config.foxes.speed, float)
    assert config.round.max_ticks == 5400 and isinstance(config.round.max_ticks, int)


def test_parameters_that_must_agree_change_together():
    config = with_overrides(
        FarmConfig(), {"apples.initial_count": "150", "apples.max_count": "200"}
    )
    assert (config.apples.initial_count, config.apples.max_count) == (150, 200)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"foxes.count": "2.5"}, r"foxes\.count: must be a whole number"),
        ({"foxes.speed": "fast"}, r"foxes\.speed: must be a number"),
        ({"foxes.count": "-1"}, r"foxes\.count: must not be negative"),
        ({"foxes.colour": "red"}, r"foxes\.colour: unknown parameter"),
        ({"weather.rain": "1"}, r"weather\.rain: unknown parameter"),
        ({"foxes": "3"}, r"foxes: unknown parameter"),
        ({"critters.species": "x"}, r"critters\.species: unknown parameter"),
        ({"critters.species.cat.speed": "5"}, r"critters\.species\.cat: unknown species"),
        ({"critters.species.mouse.tail": "5"}, r"critters\.species\.mouse\.tail: unknown"),
        ({"critters.species.mouse.speed": "0"}, r"critters\.species\.mouse\.speed: must be"),
    ],
)
def test_invalid_overrides(overrides, message):
    with pytest.raises(ConfigError, match=message):
        with_overrides(FarmConfig(), overrides)


def test_a_boolean_parameter():
    # No boolean parameter exists yet; the rule is checked on the parser directly.
    from farm.config import _parse_value

    assert _parse_value("x.flag", "true", False) is True
    assert _parse_value("x.flag", "False", True) is False
    with pytest.raises(ConfigError, match=r"x\.flag: must be true or false"):
        _parse_value("x.flag", "yes", False)


def test_fox_turn_limit():
    assert FoxConfig().max_turn is None
    assert FoxConfig(max_turn=0.1).max_turn == 0.1
    with pytest.raises(ConfigError, match=r"foxes\.max_turn"):
        FoxConfig(max_turn=0.0)
    config = FarmConfig(foxes=FoxConfig(max_turn=0.1))
    assert FarmConfig.from_dict(json.loads(json.dumps(config.to_dict()))) == config


def test_new_fox_interval():
    assert FarmConfig().new_fox_ticks == 600
    assert FarmConfig(foxes=FoxConfig(new_fox_every_s=None)).new_fox_ticks is None
    assert FarmConfig(foxes=FoxConfig(new_fox_every_s=0.001)).new_fox_ticks == 1
    with pytest.raises(ConfigError, match=r"foxes\.new_fox_every_s"):
        FoxConfig(new_fox_every_s=0.0)
    off = with_overrides(FarmConfig(), {"foxes.new_fox_every_s": "none"})
    assert off.foxes.new_fox_every_s is None
    assert FarmConfig.from_dict(json.loads(json.dumps(off.to_dict()))) == off
    assert FarmConfig.from_dict(json.loads(json.dumps(FarmConfig().to_dict()))) == FarmConfig()


def test_a_run_saved_before_new_foxes_gets_none():
    data = json.loads(json.dumps(FarmConfig().to_dict()))
    del data["foxes"]["new_fox_every_s"]
    assert FarmConfig.from_dict(data).foxes.new_fox_every_s is None
    del data["foxes"]
    assert FarmConfig.from_dict(data).foxes.new_fox_every_s == 20.0


# --- S7a: foxes come in through the gate ---


def test_unknown_entry():
    with pytest.raises(ConfigError, match=r"foxes\.entry: must be gate or corners, got 'roof'"):
        FoxConfig(entry="roof")


def test_no_gap_between_foxes():
    with pytest.raises(ConfigError, match=r"foxes\.entry_gap_s"):
        FoxConfig(entry_gap_s=0.0)
    assert FarmConfig(foxes=FoxConfig(entry_gap_s=0.001)).entry_gap_ticks == 1


def test_a_run_saved_before_the_gate_comes_in_through_the_corners():
    data = json.loads(json.dumps(FarmConfig().to_dict()))
    del data["foxes"]["entry"]
    del data["foxes"]["entry_gap_s"]
    loaded = FarmConfig.from_dict(data)
    assert loaded.foxes.entry == "corners"
    assert loaded.foxes == FoxConfig(entry="corners")


def test_a_run_saved_with_the_decoration_density():
    data = json.loads(json.dumps(FarmConfig().to_dict()))
    assert "decoration_density" not in data["render"]
    data["render"]["decoration_density"] = 0.15
    assert FarmConfig.from_dict(data) == FarmConfig()


def test_another_unknown_render_parameter():
    data = FarmConfig().to_dict()
    data["render"]["decoration_size"] = 3
    with pytest.raises(ConfigError, match=r"render\.decoration_size: unknown parameter"):
        FarmConfig.from_dict(data)


def test_corners_round_trip():
    config = FarmConfig(foxes=FoxConfig(entry="corners", entry_gap_s=2.0))
    assert json_round_trip(config) == config
    assert with_overrides(FarmConfig(), {"foxes.entry": "corners"}).foxes.entry == "corners"


def test_overriding_an_optional_parameter():
    limited = with_overrides(FarmConfig(), {"foxes.max_turn": "0.1"})
    assert limited.foxes.max_turn == 0.1
    assert with_overrides(limited, {"foxes.max_turn": "none"}).foxes.max_turn is None
    assert with_overrides(limited, {"foxes.max_turn": "0.2"}).foxes.max_turn == 0.2
    with pytest.raises(ConfigError, match=r"foxes\.max_turn: must be a number or none"):
        with_overrides(FarmConfig(), {"foxes.max_turn": "sharp"})
    with pytest.raises(ConfigError, match=r"foxes\.speed: must be a number"):
        with_overrides(FarmConfig(), {"foxes.speed": "none"})
