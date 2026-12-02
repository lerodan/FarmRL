"""Simulation configuration with the defaults from docs/PRD.md section 4.

Every tunable parameter lives here. The values are starting defaults; slice S6 tunes them.
Invalid values are rejected when a configuration is created, with an error that names
the parameter.
"""

from dataclasses import dataclass, field


class ConfigError(ValueError):
    """An invalid configuration value. The message starts with the parameter name."""


def _require(condition: bool, parameter: str, message: str) -> None:
    if not condition:
        raise ConfigError(f"{parameter}: {message}")


@dataclass(frozen=True)
class WorldConfig:
    """World size, tile grid, simulation clock and the central courtyard."""

    width: int = 2150
    height: int = 1200
    tile_size: int = 50
    ticks_per_second: int = 30
    courtyard_cols: int = 11
    courtyard_rows: int = 8

    def __post_init__(self) -> None:
        _require(self.tile_size > 0, "world.tile_size", f"must be positive, got {self.tile_size}")
        _require(
            self.width > 0 and self.width % self.tile_size == 0,
            "world.width",
            f"must be a positive multiple of world.tile_size ({self.tile_size}), got {self.width}",
        )
        _require(
            self.height > 0 and self.height % self.tile_size == 0,
            "world.height",
            f"must be a positive multiple of world.tile_size ({self.tile_size}), got {self.height}",
        )
        _require(
            self.cols >= 3 and self.rows >= 3,
            "world.width/world.height",
            f"need at least 3 x 3 tiles to fit a fence and an inside, got {self.cols} x "
            f"{self.rows}",
        )
        _require(
            self.ticks_per_second > 0,
            "world.ticks_per_second",
            f"must be positive, got {self.ticks_per_second}",
        )
        inside_cols, inside_rows = self.cols - 2, self.rows - 2
        _require(
            0 < self.courtyard_cols <= inside_cols and 0 < self.courtyard_rows <= inside_rows,
            "world.courtyard_cols/world.courtyard_rows",
            f"a courtyard of {self.courtyard_cols} x {self.courtyard_rows} tiles does not fit "
            f"inside the fence ({inside_cols} x {inside_rows} tiles)",
        )

    @property
    def cols(self) -> int:
        return self.width // self.tile_size

    @property
    def rows(self) -> int:
        return self.height // self.tile_size


@dataclass(frozen=True)
class AppleConfig:
    """How apples appear on the field."""

    initial_count: int = 70
    spawn_interval_ticks: int = 4
    max_count: int = 110
    radius: float = 10.0

    def __post_init__(self) -> None:
        _require(self.max_count > 0, "apples.max_count", f"must be positive, got {self.max_count}")
        _require(
            0 <= self.initial_count <= self.max_count,
            "apples.initial_count",
            f"must be between 0 and apples.max_count ({self.max_count}), got {self.initial_count}",
        )
        _require(
            self.spawn_interval_ticks > 0,
            "apples.spawn_interval_ticks",
            f"must be positive, got {self.spawn_interval_ticks}",
        )
        _require(self.radius > 0, "apples.radius", f"must be positive, got {self.radius}")


@dataclass(frozen=True)
class RenderConfig:
    """Visual-only settings. Nothing here affects the simulation."""

    decoration_seed: int = 7
    decoration_density: float = 0.15
    hud_font_size: int = 22

    def __post_init__(self) -> None:
        _require(
            0.0 <= self.decoration_density <= 1.0,
            "render.decoration_density",
            f"must be between 0 and 1, got {self.decoration_density}",
        )
        _require(
            self.hud_font_size > 0,
            "render.hud_font_size",
            f"must be positive, got {self.hud_font_size}",
        )


@dataclass(frozen=True)
class FarmConfig:
    """The whole configuration: one object, passed to the simulation and the renderer."""

    world: WorldConfig = field(default_factory=WorldConfig)
    apples: AppleConfig = field(default_factory=AppleConfig)
    render: RenderConfig = field(default_factory=RenderConfig)

    def __post_init__(self) -> None:
        inside_w = self.world.width - 2 * self.world.tile_size
        inside_h = self.world.height - 2 * self.world.tile_size
        _require(
            2 * self.apples.radius < min(inside_w, inside_h),
            "apples.radius",
            f"an apple of radius {self.apples.radius} does not fit inside the fence",
        )
