import pytest

from farm.config import AppleConfig, ConfigError, FarmConfig, WorldConfig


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
