"""Simulation configuration with the defaults from docs/PRD.md sections 4 and 5.

Every tunable parameter lives here. The values are starting defaults; slice S6 tunes them.
Invalid values are rejected when a configuration is created, with an error that names
the parameter.
"""

import math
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
class SpeciesConfig:
    """One critter species: its body trade-offs and its sprite in `assets/`."""

    name: str
    sprite: str
    speed: float
    """Distance covered in one tick at full throttle."""
    energy_per_apple_s: float
    """Seconds of life one apple gives."""
    max_energy_s: float
    """Seconds of life in a full reserve. Eating never goes above it."""

    def __post_init__(self) -> None:
        _require(bool(self.name), "critters.species.name", "must not be empty")
        prefix = f"critters.species[{self.name}]"
        _require(bool(self.sprite), f"{prefix}.sprite", "must not be empty")
        for parameter in ("speed", "energy_per_apple_s", "max_energy_s"):
            value = getattr(self, parameter)
            _require(value > 0, f"{prefix}.{parameter}", f"must be positive, got {value}")


BIRD = SpeciesConfig("bird", "bird.png", speed=8.0, energy_per_apple_s=4.0, max_energy_s=10.0)
RABBIT = SpeciesConfig(
    "rabbit", "rabbit.png", speed=6.75, energy_per_apple_s=8.0, max_energy_s=20.0
)
MOUSE = SpeciesConfig("mouse", "mouse.png", speed=5.75, energy_per_apple_s=15.0, max_energy_s=35.0)


@dataclass(frozen=True)
class CritterConfig:
    """The critter population: species and the body settings they share."""

    per_species: int = 40
    radius: float = 14.0
    max_turn: float = 0.2
    """Largest heading change in one tick, in radians."""
    species: tuple[SpeciesConfig, ...] = (BIRD, RABBIT, MOUSE)

    def __post_init__(self) -> None:
        _require(
            self.per_species > 0,
            "critters.per_species",
            f"must be positive, got {self.per_species}",
        )
        _require(self.radius > 0, "critters.radius", f"must be positive, got {self.radius}")
        _require(self.max_turn > 0, "critters.max_turn", f"must be positive, got {self.max_turn}")
        _require(len(self.species) > 0, "critters.species", "needs at least one species")
        names = [species.name for species in self.species]
        _require(
            len(set(names)) == len(names),
            "critters.species",
            f"names must be unique, got {names}",
        )

    @property
    def count(self) -> int:
        """Critters in a full world, all species together."""
        return self.per_species * len(self.species)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(species.name for species in self.species)


@dataclass(frozen=True)
class BrainConfig:
    """The critter brain: hidden layer size and generation-0 initialization."""

    hidden: int = 16
    init_std: float = 0.5
    """Standard deviation of every gene in a generation-0 genome."""

    def __post_init__(self) -> None:
        _require(self.hidden > 0, "brain.hidden", f"must be positive, got {self.hidden}")
        _require(self.init_std > 0, "brain.init_std", f"must be positive, got {self.init_std}")


@dataclass(frozen=True)
class FoxConfig:
    """The foxes: scripted predators that wait in the corner openings, then chase critters."""

    count: int = 4
    radius: float = 20.0
    speed: float = 5.0
    """Distance covered in one tick."""
    grace_s: float = 3.0
    """Seconds the foxes wait in the openings at the start of a round."""
    rest_s: float = 1.0
    """Seconds a fox stands still after a catch."""

    def __post_init__(self) -> None:
        _require(self.count >= 0, "foxes.count", f"must not be negative, got {self.count}")
        _require(self.radius > 0, "foxes.radius", f"must be positive, got {self.radius}")
        _require(self.speed > 0, "foxes.speed", f"must be positive, got {self.speed}")
        _require(self.grace_s >= 0, "foxes.grace_s", f"must not be negative, got {self.grace_s}")
        _require(self.rest_s >= 0, "foxes.rest_s", f"must not be negative, got {self.rest_s}")


@dataclass(frozen=True)
class RoundConfig:
    """When a round ends."""

    max_ticks: int = 2700
    """Tick cap: the round ends here if it has not ended before."""
    end_alive: int = 2
    """The round ends when every species has at most this many critters alive."""

    def __post_init__(self) -> None:
        _require(self.max_ticks > 0, "round.max_ticks", f"must be positive, got {self.max_ticks}")
        _require(
            self.end_alive >= 0, "round.end_alive", f"must not be negative, got {self.end_alive}"
        )


def spawn_grid(width: float, height: float, count: int) -> tuple[int, int]:
    """Columns and rows of the spawn grid over a `width` x `height` area.

    The cells are as close to square as possible, and there are at least `count` of them.
    Spawning places one critter's body inside each chosen cell, so no two bodies overlap
    when every cell is at least one body diameter wide and tall.
    """
    cols = max(1, math.ceil(math.sqrt(count * width / height)))
    rows = math.ceil(count / cols)
    return cols, rows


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
    critters: CritterConfig = field(default_factory=CritterConfig)
    brain: BrainConfig = field(default_factory=BrainConfig)
    foxes: FoxConfig = field(default_factory=FoxConfig)
    round: RoundConfig = field(default_factory=RoundConfig)
    render: RenderConfig = field(default_factory=RenderConfig)

    def __post_init__(self) -> None:
        inside_w = self.world.width - 2 * self.world.tile_size
        inside_h = self.world.height - 2 * self.world.tile_size
        _require(
            2 * self.apples.radius < min(inside_w, inside_h),
            "apples.radius",
            f"an apple of radius {self.apples.radius} does not fit inside the fence",
        )
        _require(
            2 * self.foxes.radius < min(inside_w, inside_h),
            "foxes.radius",
            f"a fox of radius {self.foxes.radius} does not fit inside the fence",
        )
        court_w, court_h = self.courtyard_size
        cols, rows = spawn_grid(court_w, court_h, self.critters.count)
        diameter = 2 * self.critters.radius
        _require(
            court_w / cols >= diameter and court_h / rows >= diameter,
            "critters.per_species",
            f"{self.critters.count} critters do not fit in the courtyard ({court_w} x "
            f"{court_h} units) without overlapping, at a body radius of {self.critters.radius}",
        )

    @property
    def fox_grace_ticks(self) -> int:
        """The grace period in whole ticks: foxes neither move nor catch up to this tick."""
        return round(self.foxes.grace_s * self.world.ticks_per_second)

    @property
    def fox_rest_ticks(self) -> int:
        """Ticks a fox rests after a catch."""
        return round(self.foxes.rest_s * self.world.ticks_per_second)

    @property
    def courtyard_size(self) -> tuple[int, int]:
        """Width and height of the courtyard, in world units."""
        size = self.world.tile_size
        return self.world.courtyard_cols * size, self.world.courtyard_rows * size
