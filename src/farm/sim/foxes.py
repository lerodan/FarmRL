"""Foxes: the scripted predators of the farm.

Foxes wait in the corner openings during a grace period, walk in through the gap, then
chase the nearest living critter of any species. A fox that touches a critter catches it
and rests before it moves or catches again. Foxes push each other apart so that they do
not merge into one pack. They have no brain and use no randomness.

New foxes keep coming: one every `foxes.new_fox_every_s` seconds after the grace period, each
at the next corner opening in turn, walking in like the first ones. So the farm gets more
dangerous as the round goes on, and few critters live to the tick cap.

State is one row per fox in parallel numpy arrays, in fox order. As for critters, each rule
is a function over whole arrays, with no per-fox Python loop.
"""

import numpy as np

from farm.config import FarmConfig
from farm.sim.critters import nearest_pairs, push_apart
from farm.sim.layout import FarmLayout


class Foxes:
    """Every fox of one world, as parallel arrays."""

    def __init__(self, config: FarmConfig, layout: FarmLayout) -> None:
        fox = config.foxes
        self.radius = fox.radius
        self.speed = fox.speed
        self.grace_ticks = config.fox_grace_ticks
        """Foxes neither move nor catch up to and including this tick."""
        self.rest_ticks = config.fox_rest_ticks

        # Where a fox's center may be once inside: one fox radius inside the fence.
        inside = layout.interior
        r = fox.radius
        self.low = np.array([inside.left + r, inside.top + r])
        self.high = np.array([inside.right - r, inside.bottom - r])

        self.openings = np.array(layout.openings, dtype=np.float64)
        self.new_fox_ticks = config.new_fox_ticks
        """Ticks between new foxes after the grace period; None when no new foxes come."""
        self.pos = self.openings[np.arange(fox.count) % len(self.openings)].reshape(-1, 2)
        """Fox centers, shape (k, 2). Fox i starts at opening i % 4, new foxes included."""
        self.entry = np.clip(self.pos, self.low, self.high)
        """Where each fox comes inside: the corner of the fox area next to its opening."""
        self.inside = np.zeros(fox.count, dtype=bool)
        """Whether each fox has reached its entry point. Only foxes inside chase or push."""
        self.rest = np.zeros(fox.count, dtype=np.int32)
        """Ticks of rest left after a catch; 0 when the fox is active."""
        self.max_turn = fox.max_turn
        """Largest heading change of a chasing fox per tick; None turns at once."""
        offset = self.entry - self.pos
        self.heading = np.arctan2(offset[:, 1], offset[:, 0])
        """Direction each fox faces, in radians: at first along its walk in. Used only with
        a turn limit."""

    @property
    def count(self) -> int:
        return len(self.pos)

    def hunt(
        self, tick: int, critter_pos: np.ndarray, critter_alive: np.ndarray, critter_radius: float
    ) -> np.ndarray:
        """Run the fox part of the tick that ends at `tick`. Returns the critter rows caught.

        In order: active foxes walk in or chase, foxes inside push each other apart, then
        active foxes catch. During the grace period nothing happens. A fox that catches rests
        for `rest_ticks` ticks: it neither moves by itself nor catches until then. Last, on
        every `new_fox_ticks`-th tick after the grace period, a new fox arrives (`arrive`).
        A world created with no foxes gets none.
        """
        if tick <= self.grace_ticks or self.count == 0:
            return np.empty(0, dtype=np.intp)

        active = self.rest == 0
        walking = active & ~self.inside
        chasing = active & self.inside
        if walking.any():
            self.pos[walking] = move_toward(self.pos[walking], self.entry[walking], self.speed)
            self.inside |= walking & np.all(self.pos == self.entry, axis=1)
        if chasing.any() and self.max_turn is None:
            self.pos[chasing] = chase(
                self.pos[chasing], critter_pos, critter_alive, self.speed, self.low, self.high
            )
        elif chasing.any():
            self.pos[chasing], self.heading[chasing] = chase_turning(
                self.pos[chasing],
                self.heading[chasing],
                critter_pos,
                critter_alive,
                self.speed,
                self.max_turn,
                self.low,
                self.high,
            )
        push_apart(self.pos, self.inside, self.radius, self.low, self.high)

        hunters = np.flatnonzero(active)
        foxes, caught = catch(
            self.pos[hunters], critter_pos, critter_alive, reach=self.radius + critter_radius
        )
        self.rest[~active] -= 1
        self.rest[hunters[foxes]] = self.rest_ticks
        if self.new_fox_ticks is not None and (tick - self.grace_ticks) % self.new_fox_ticks == 0:
            self.arrive()
        return caught

    def arrive(self) -> None:
        """Add a fox at the next corner opening in turn: fox i at opening i % 4.

        It stands in its opening at the end of this tick and walks in from the next one,
        as the first foxes do after the grace period.
        """
        start = self.openings[self.count % len(self.openings)]
        entry = np.clip(start, self.low, self.high)
        offset = entry - start
        self.pos = np.concatenate([self.pos, start[None, :]])
        self.entry = np.concatenate([self.entry, entry[None, :]])
        self.inside = np.concatenate([self.inside, np.zeros(1, dtype=bool)])
        self.rest = np.concatenate([self.rest, np.zeros(1, dtype=self.rest.dtype)])
        self.heading = np.concatenate([self.heading, [np.arctan2(offset[1], offset[0])]])


def move_toward(pos: np.ndarray, target: np.ndarray, speed: float) -> np.ndarray:
    """Each row of `pos` moved straight toward the same row of `target`, by at most `speed`.

    A point within `speed` of its target lands exactly on it.
    """
    offset = target - pos
    dist = np.hypot(offset[:, 0], offset[:, 1])
    arrives = dist <= speed
    step = offset * (speed / np.where(arrives, 1.0, dist))[:, None]
    return np.where(arrives[:, None], target, pos + step)


def chase(
    pos: np.ndarray,
    critter_pos: np.ndarray,
    critter_alive: np.ndarray,
    speed: float,
    low: np.ndarray,
    high: np.ndarray,
) -> np.ndarray:
    """Foxes at `pos` moved toward their nearest living critter, then clipped to [low, high].

    Nearest is by distance between centers, any species; on equal distances the critter
    that comes first in genome order. With no living critter, foxes stay where they are.
    """
    targets = nearest_critters(pos, critter_pos, critter_alive)
    if targets is None:
        return pos.copy()
    return np.clip(move_toward(pos, targets, speed), low, high)


def chase_turning(
    pos: np.ndarray,
    heading: np.ndarray,
    critter_pos: np.ndarray,
    critter_alive: np.ndarray,
    speed: float,
    max_turn: float,
    low: np.ndarray,
    high: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Foxes with a turn limit: each turns toward its nearest living critter by at most
    `max_turn` radians, then moves by `speed` along its new heading, clipped to [low, high].

    Returns the new positions and headings. A target exactly behind turns the fox toward
    negative angles. With no living critter, foxes stay where they are, facing the same way.
    """
    targets = nearest_critters(pos, critter_pos, critter_alive)
    if targets is None:
        return pos.copy(), heading.copy()
    offset = targets - pos
    wanted = np.arctan2(offset[:, 1], offset[:, 0])
    turn = np.clip(_wrap(wanted - heading), -max_turn, max_turn)
    turned = _wrap(heading + turn)
    step = speed * np.stack([np.cos(turned), np.sin(turned)], axis=1)
    return np.clip(pos + step, low, high), turned


def nearest_critters(
    pos: np.ndarray, critter_pos: np.ndarray, critter_alive: np.ndarray
) -> np.ndarray | None:
    """The position of each fox's nearest living critter, or None if no critter is alive.

    Nearest is by distance between centers, any species; on equal distances the critter
    that comes first in genome order.
    """
    living = np.flatnonzero(critter_alive)
    if living.size == 0:
        return None
    targets = critter_pos[living]
    offset = targets[None, :, :] - pos[:, None, :]
    nearest = np.hypot(offset[..., 0], offset[..., 1]).argmin(axis=1)
    return targets[nearest]


def _wrap(angle: np.ndarray) -> np.ndarray:
    """Angles brought into [-pi, pi)."""
    return (angle + np.pi) % (2 * np.pi) - np.pi


def catch(
    fox_pos: np.ndarray, critter_pos: np.ndarray, critter_alive: np.ndarray, reach: float
) -> tuple[np.ndarray, np.ndarray]:
    """Which foxes catch which living critters within `reach` of their centers.

    Each fox catches at most one critter and each critter is caught by at most one fox,
    nearest first, ties to the lower fox (see `nearest_pairs`). Returns the catching foxes,
    as indices into `fox_pos`, and the critters they catch, as critter rows.
    """
    living = np.flatnonzero(critter_alive)
    foxes, targets = nearest_pairs(fox_pos, critter_pos[living], reach)
    return foxes, living[targets]
