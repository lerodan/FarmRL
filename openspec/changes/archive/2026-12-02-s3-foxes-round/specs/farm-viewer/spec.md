# Spec Delta

## ADDED Requirements

### Requirement: Foxes on screen
Each fox SHALL be drawn with `fox.png`, upright, centered on its position and scaled to fit a square as wide as its body (40 units by default), from tick 0, including while it waits in a corner opening. Foxes SHALL have no heading marker and no energy gauge.

#### Scenario: Foxes at the start
- **WHEN** a frame is rendered for a world with the default configuration at tick 0
- **THEN** 4 fox sprites are drawn, centered on the four corner openings

#### Scenario: Fox sprite size
- **WHEN** the fox sprite is loaded with the default configuration
- **THEN** it fits a 40 × 40 square and touches at least two opposite sides of it

## MODIFIED Requirements

### Requirement: Watch critters with random brains
`farm watch --random` SHALL open a window that plays one round with 40 critters of each species, whose brains are generation-0 genomes drawn from the seed, and the foxes, at 30 ticks per second of real time. When the round ends, the window SHALL keep showing its last frame until the user closes the window or presses Esc. `--seed N` SHALL select both the round and the brains; `--scale` SHALL work as in `--empty`.

#### Scenario: Running random critters
- **WHEN** the user runs `farm watch --random`
- **THEN** a window shows 120 critters of 3 species moving in varied ways and bumping instead of overlapping, some eating, some starving and some caught by the foxes, and the program exits with status 0 when the window is closed

#### Scenario: End of the round in the window
- **WHEN** the round in `farm watch --random` ends
- **THEN** the farm stops moving, the HUD says the round is over, and the window stays open until the user closes it or presses Esc

#### Scenario: Same seed, same critters
- **WHEN** the user renders two snapshots with `--random`, the same seed and the same tick
- **THEN** the two images are identical

### Requirement: Drawn farm
The frame SHALL show, from bottom to top: grass on every ground tile, a decoration layer of plants, the stone courtyard, the fence along the border with open corners, the apples, the critters, the foxes, then the critters' energy gauges. The decoration layer SHALL be the same in every run, whatever the round seed.

#### Scenario: Same farm for every seed
- **WHEN** two frames of the empty farm are rendered at tick 0 with different round seeds
- **THEN** their pixels are identical everywhere except where apples are drawn

#### Scenario: Critters above apples
- **WHEN** a critter stands on an apple it cannot eat
- **THEN** the critter's sprite is drawn over the apple

#### Scenario: Foxes above critters
- **WHEN** a resting fox overlaps a living critter
- **THEN** the fox's sprite is drawn over the critter's

### Requirement: HUD
The frame SHALL show a small HUD with the current tick, the simulated time in seconds, and the number of apples on the field out of the cap. When the world has critters, the HUD SHALL also show the number of critters alive in each species, the number of critters that starved and the number caught so far, and, once the round is over, that it is over and why.

#### Scenario: HUD content
- **WHEN** the window shows a world at tick 60 holding 85 apples with a cap of 110
- **THEN** the HUD reads tick 60, 2.0 s, and 85/110 apples

#### Scenario: HUD with critters
- **WHEN** the window shows a world at tick 600 holding 85 apples with a cap of 110, with 40 birds, 38 rabbits and 40 mice alive, 1 critter starved and 1 caught
- **THEN** the HUD reads tick 600, 20.0 s, 85/110 apples, bird 40, rabbit 38, mouse 40, starved 1 and caught 1

#### Scenario: HUD at the end of the round
- **WHEN** the window shows a world whose round ended at tick 812 because few critters were left, with 70 critters starved and 44 caught
- **THEN** the HUD reads tick 812, starved 70 and caught 44, and says the round is over because few critters are left

### Requirement: Headless snapshot
`farm snapshot --empty --ticks N --out FILE` and `farm snapshot --random --ticks N --out FILE` SHALL run the farm in that mode for N ticks without opening a window and write the frame at that tick to FILE as a 2150 × 1200 PNG. With `--random`, if the round ends before tick N, the snapshot SHALL stop there and write the frame of the round's last tick. `--seed` SHALL work as in `watch`. Energy gauges SHALL be shown.

#### Scenario: Writing a snapshot
- **WHEN** the user runs `farm snapshot --empty --ticks 180 --out frame.png`
- **THEN** no window opens, `frame.png` is a 2150 × 1200 PNG showing the farm at tick 180, and the program exits with status 0

#### Scenario: Snapshot with critters
- **WHEN** the user runs `farm snapshot --random --ticks 90 --out frame.png`
- **THEN** no window opens, `frame.png` is a 2150 × 1200 PNG showing the farm, its critters and the foxes at tick 90, and the program exits with status 0

#### Scenario: Snapshot past the end of the round
- **WHEN** the user runs `farm snapshot --random --ticks 5000 --out frame.png`
- **THEN** `frame.png` shows the farm at the tick the round ended, at or before tick 2700, and the program exits with status 0
