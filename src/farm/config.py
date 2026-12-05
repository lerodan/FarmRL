"""Simulation and evolution configuration, with the defaults from docs/PRD.md sections 4 to 6.

Every tunable parameter lives here. The values are starting defaults; slice S6 tunes them.
Invalid values are rejected when a configuration is created, with an error that names
the parameter.
"""

import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, fields
from typing import Any, get_args

from farm.neuro.genetic import GeneticParams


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
    spawn_interval_ticks: int = 1
    max_count: int = 200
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
        prefix = f"critters.species.{self.name}"
        _require(bool(self.sprite), f"{prefix}.sprite", "must not be empty")
        for parameter in ("speed", "energy_per_apple_s", "max_energy_s"):
            value = getattr(self, parameter)
            _require(value > 0, f"{prefix}.{parameter}", f"must be positive, got {value}")


BIRD = SpeciesConfig("bird", "bird.png", speed=8.0, energy_per_apple_s=6.0, max_energy_s=15.0)
RABBIT = SpeciesConfig(
    "rabbit", "rabbit.png", speed=6.75, energy_per_apple_s=8.0, max_energy_s=20.0
)
MOUSE = SpeciesConfig("mouse", "mouse.png", speed=6.25, energy_per_apple_s=15.0, max_energy_s=35.0)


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


FOX_ENTRIES = ("gate", "corners")
"""Where foxes come in: through the gate in the middle of the bottom fence, one at a time, or
from the four corner openings, all at once (how runs saved before slice S7a were trained)."""


@dataclass(frozen=True)
class FoxConfig:
    """The foxes: scripted predators that come in through the gate, then chase critters."""

    count: int = 4
    radius: float = 20.0
    speed: float = 4.5
    """Distance covered in one tick."""
    grace_s: float = 3.0
    """Seconds at the start of a round in which foxes neither move nor catch."""
    rest_s: float = 1.0
    """Seconds a fox stands still after a catch."""
    max_turn: float | None = None
    """Largest heading change of a chasing fox in one tick, in radians; None turns at once."""
    new_fox_every_s: float | None = 20.0
    """Seconds between new foxes, counted from the end of the grace period; None adds none."""
    entry: str = "gate"
    """Where foxes come in: one of `FOX_ENTRIES`."""
    entry_gap_s: float = 1.0
    """Seconds between the first foxes coming in through the gate. Unused with `corners`."""

    def __post_init__(self) -> None:
        _require(self.count >= 0, "foxes.count", f"must not be negative, got {self.count}")
        _require(
            self.entry in FOX_ENTRIES,
            "foxes.entry",
            f"must be {' or '.join(FOX_ENTRIES)}, got {self.entry!r}",
        )
        _require(
            self.entry_gap_s > 0,
            "foxes.entry_gap_s",
            f"must be positive, got {self.entry_gap_s}",
        )
        _require(
            self.max_turn is None or self.max_turn > 0,
            "foxes.max_turn",
            f"must be positive or none, got {self.max_turn}",
        )
        _require(
            self.new_fox_every_s is None or self.new_fox_every_s > 0,
            "foxes.new_fox_every_s",
            f"must be positive or none, got {self.new_fox_every_s}",
        )
        _require(self.radius > 0, "foxes.radius", f"must be positive, got {self.radius}")
        _require(self.speed > 0, "foxes.speed", f"must be positive, got {self.speed}")
        _require(self.grace_s >= 0, "foxes.grace_s", f"must not be negative, got {self.grace_s}")
        _require(self.rest_s >= 0, "foxes.rest_s", f"must not be negative, got {self.rest_s}")


@dataclass(frozen=True)
class RoundConfig:
    """When a round ends."""

    max_ticks: int = 5400
    """Tick cap: the round ends here if it has not ended before."""
    end_alive: int = 2
    """The round ends when every species has at most this many critters alive."""

    def __post_init__(self) -> None:
        _require(self.max_ticks > 0, "round.max_ticks", f"must be positive, got {self.max_ticks}")
        _require(
            self.end_alive >= 0, "round.end_alive", f"must not be negative, got {self.end_alive}"
        )


@dataclass(frozen=True)
class EvolutionConfig:
    """The evolution loop and its genetic algorithm (docs/PRD.md section 6)."""

    elites: int = 2
    """Top genomes of each species copied unchanged into the next generation."""
    parents: int = 8
    """Size of each species' parent pool: its top genomes that may reproduce."""
    mutation_rate: float = 0.1
    """Probability that a child gene is mutated."""
    mutation_std: float = 0.2
    """Standard deviation of the Gaussian noise added to a mutated gene."""
    rounds_per_generation: int = 1
    """Rounds each generation plays, each with its own seed; fitness is their average."""

    def __post_init__(self) -> None:
        _require(self.elites >= 0, "evolution.elites", f"must not be negative, got {self.elites}")
        _require(
            self.parents >= 2,
            "evolution.parents",
            f"needs at least 2 genomes to pair, got {self.parents}",
        )
        _require(
            0.0 <= self.mutation_rate <= 1.0,
            "evolution.mutation_rate",
            f"must be between 0 and 1, got {self.mutation_rate}",
        )
        _require(
            self.mutation_std >= 0,
            "evolution.mutation_std",
            f"must not be negative, got {self.mutation_std}",
        )
        _require(
            self.rounds_per_generation > 0,
            "evolution.rounds_per_generation",
            f"must be positive, got {self.rounds_per_generation}",
        )

    def genetic_params(self) -> GeneticParams:
        return GeneticParams(self.elites, self.parents, self.mutation_rate, self.mutation_std)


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
    """Seeds the lawn and the dirt courtyard, so every run draws the same farm."""
    hud_font_size: int = 22

    def __post_init__(self) -> None:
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
    evolution: EvolutionConfig = field(default_factory=EvolutionConfig)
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

    def to_dict(self) -> dict[str, Any]:
        """Every parameter, as plain values that JSON can hold."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "FarmConfig":
        """The configuration described by `to_dict()` output, checked like a new one.

        A missing section or parameter takes its default. An unknown one is an error, so a
        typo in a hand-edited file is never silently ignored. Two exceptions keep older runs
        as they were trained: a `foxes` section without `new_fox_every_s` was saved before
        new foxes existed, so it gets none, and one without `entry` was saved before the gate,
        so its foxes come in through the corners. And `render.decoration_density`, removed in
        slice S7a with the decoration layer it sized, is ignored.
        """
        _check_keys(data, _SECTIONS, prefix="")
        sections = {}
        for name, section in _SECTIONS.items():
            if name not in data:
                continue
            values = dict(data[name])
            if section is RenderConfig:
                values.pop(REMOVED_RENDER_PARAMETER, None)
            _check_keys(values, {f.name for f in fields(section)}, prefix=f"{name}.")
            if section is FoxConfig:
                values.setdefault("new_fox_every_s", None)
                values.setdefault("entry", "corners")
            if section is CritterConfig and "species" in values:
                names = {f.name for f in fields(SpeciesConfig)}
                for species in values["species"]:
                    _check_keys(species, names, prefix="critters.species.")
                values["species"] = tuple(SpeciesConfig(**s) for s in values["species"])
            sections[name] = section(**values)
        return cls(**sections)

    def check_trainable(self) -> None:
        """Fail with `ConfigError` unless the evolution settings fit the population.

        A world with fewer critters than the parent pool is fine to simulate, so this is
        checked when training starts rather than when the configuration is created.
        """
        per_species = self.critters.per_species
        for parameter in ("elites", "parents"):
            value = getattr(self.evolution, parameter)
            _require(
                value <= per_species,
                f"evolution.{parameter}",
                f"must not exceed critters.per_species ({per_species}), got {value}",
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
    def new_fox_ticks(self) -> int | None:
        """Ticks between new foxes, at least 1; None when no new foxes come."""
        every = self.foxes.new_fox_every_s
        if every is None:
            return None
        return max(1, round(every * self.world.ticks_per_second))

    @property
    def entry_gap_ticks(self) -> int:
        """Ticks between the first foxes coming in through the gate, at least 1."""
        return max(1, round(self.foxes.entry_gap_s * self.world.ticks_per_second))

    @property
    def courtyard_size(self) -> tuple[int, int]:
        """Width and height of the courtyard, in world units."""
        size = self.world.tile_size
        return self.world.courtyard_cols * size, self.world.courtyard_rows * size


REMOVED_RENDER_PARAMETER = "decoration_density"
"""Saved by runs before slice S7a; ignored when they load."""

_SECTIONS = {f.name: f.type for f in fields(FarmConfig)}
"""Section name -> its configuration class, in the order of `FarmConfig`."""


def with_overrides(config: FarmConfig, overrides: Mapping[str, str]) -> FarmConfig:
    """`config` with some parameters changed, as `farm train --set PARAM=VALUE` does.

    A parameter is named `section.parameter`, such as `foxes.speed`, or, for a species,
    `critters.species.<species name>.<parameter>`. Each value is text, read as the type of
    the value it replaces: an integer parameter takes `3` but not `2.5`, a float takes `3` or
    `4.5`, a boolean takes `true` or `false`. The new configuration is checked as a whole, so
    two parameters that must agree can change together. Raises `ConfigError`, naming the
    parameter, for an unknown parameter or an invalid value.
    """
    data = config.to_dict()
    for path, text in overrides.items():
        keys = path.split(".")
        if keys[:2] == ["critters", "species"] and len(keys) == 4:
            by_name = {species["name"]: species for species in data["critters"]["species"]}
            _require(keys[2] in by_name, ".".join(keys[:3]), "unknown species")
            section, key, cls = by_name[keys[2]], keys[3], SpeciesConfig
        elif len(keys) == 2 and isinstance(data.get(keys[0]), dict):
            section, key, cls = data[keys[0]], keys[1], _SECTIONS[keys[0]]
        else:
            raise ConfigError(f"{path}: unknown parameter")
        _require(
            key in section and not isinstance(section[key], dict | list | tuple),
            path,
            "unknown parameter",
        )
        optional = type(None) in get_args({f.name: f.type for f in fields(cls)}[key])
        section[key] = _parse_value(path, text, section[key], optional)
    return FarmConfig.from_dict(data)


def _parse_value(path: str, text: str, current: Any, optional: bool = False) -> Any:
    """`text` read as the type of `current`, the value it replaces.

    An optional parameter also takes `none`; while it is none, any number is accepted.
    """
    word = text.strip()
    if optional and word.lower() == "none":
        return None
    if current is None:
        try:
            return float(word)
        except ValueError:
            raise ConfigError(f"{path}: must be a number or none, got {text!r}") from None
    if isinstance(current, bool):
        _require(word.lower() in ("true", "false"), path, f"must be true or false, got {text!r}")
        return word.lower() == "true"
    try:
        if isinstance(current, int):
            return int(word)
        if isinstance(current, float):
            return float(word)
    except ValueError:
        kind = "a whole number" if isinstance(current, int) else "a number"
        raise ConfigError(f"{path}: must be {kind}, got {text!r}") from None
    return text


def _check_keys(values: Mapping[str, Any], known, prefix: str) -> None:
    for key in values:
        _require(key in known, f"{prefix}{key}", "unknown parameter")
