# Proposal

## Why

After slice S2, critters sense, move, eat and starve, but nothing threatens them and a world runs forever. Slice S3 adds the two things that turn the farm into a game that can be scored: foxes, the danger the critters must learn to avoid, and a round that ends on its own and reports how long each critter lived. The genetic algorithm in S4 needs exactly that report: fitness is ticks alive, one number per critter per round.

## What Changes

- Four foxes with the PRD §4.4 defaults: radius 20, speed 5.0 units per tick, one at each corner opening. They wait in the openings during a 3-second grace period, then walk in through the gap.
- Fox AI: every tick, each fox moves straight toward the nearest living critter of any species. A fox that touches a critter catches it, one critter per touch, then stands still for 30 ticks before it can move or catch again. Foxes push each other apart, so four foxes chasing the same critter do not merge.
- Critters can now die in two ways: starved or caught. A critter caught in a tick does not eat in that tick.
- The fox sensors (inputs 4–9) now see the real foxes, including foxes still waiting in the openings.
- The round: one fixed order of steps per tick (PRD §4.5). The round ends when every species has 2 or fewer critters alive, or at the tick cap of 2700 ticks (90 s). At the end, each critter has a result: ticks alive, apples eaten, and cause of death (starved, caught, or survived).
- A headless call that plays one whole round from a configuration, a seed and genomes, and returns the results. S4 builds its environment on it.
- `farm watch --random` plays one full round with foxes and stops on the last frame when the round ends. `farm snapshot --random --ticks N` stops early if the round ends first. Foxes are drawn with their sprite, and the HUD adds deaths by cause and says when the round is over.

## Capabilities

### New Capabilities

- `foxes`: the scripted predators: how many there are and where they wait, the grace period, entering the farm, chasing, catching, resting after a catch, staying inside the fence, and pushing each other apart.
- `round-lifecycle`: one round from start to end: the order of steps in a tick, the end condition, the tick cap, and the per-critter results the round reports.

### Modified Capabilities

- `critters`: critters can now be caught by foxes, so the per-critter records gain a second cause of death; the tick-order requirement moves to `round-lifecycle`, because it now orders foxes too.
- `critter-senses`: the fox inputs describe the four real foxes, including foxes waiting in the openings.
- `farm-viewer`: foxes are drawn; the HUD shows deaths by cause and the end of the round; `watch --random` and `snapshot --random` play one round and stop when it ends.
- `simulation-core`: determinism now covers foxes and the round results.

## Impact

- New code: `src/farm/sim/foxes.py` (fox state and rules) and `src/farm/sim/round.py` (end condition, results, playing a whole round), plus their tests.
- Changed code: `config.py` (fox and round settings), `sim/critters.py` (the caught cause, and a nearest-pair helper shared by eating and catching), `sim/world.py` (foxes in the tick, the end of the round), `render/assets.py` and `render/frame.py` (fox sprite, HUD), `app.py` (stop at the end of the round), `README.md`.
- Existing S2 tests that assume a farm without foxes, or a world that never ends, set zero foxes or a smaller end threshold in their configuration. Their expected behavior does not change.
- `World.step()` refuses to run once the round is over, so results cannot drift after the end.
- No new dependencies.
