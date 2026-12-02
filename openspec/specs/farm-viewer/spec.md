# farm-viewer Specification

## Purpose

Defines the `farm` command-line program and what it shows on screen or writes to disk: the farm drawn with its assets, the apples, the HUD, the watch window that fits the screen, and headless snapshots.

## Requirements

### Requirement: Command-line program
The project SHALL install a `farm` command with subcommands. In this slice it SHALL offer `watch` and `snapshot`.

#### Scenario: Help lists the subcommands
- **WHEN** the user runs `farm --help`
- **THEN** the output lists the `watch` and `snapshot` subcommands and exits with status 0

### Requirement: Watch the empty farm
`farm watch --empty` SHALL open a window that runs the farm with apples only, at 30 ticks per second of real time, one tick per frame, until the user closes the window or presses Esc. `--seed N` SHALL select the round seed; the default seed is 0.

#### Scenario: Running the empty farm
- **WHEN** the user runs `farm watch --empty`
- **THEN** a window shows the fenced farm, apples appear over time up to the cap, and the program exits with status 0 when the window is closed

#### Scenario: Missing mode
- **WHEN** the user runs `farm watch` without a mode such as `--empty` or `--random`
- **THEN** the program prints a usage error that names the available modes, `--empty` and `--random`, and exits with a non-zero status

### Requirement: Watch critters with random brains
`farm watch --random` SHALL open a window that runs a world with 40 critters of each species, whose brains are generation-0 genomes drawn from the seed, at 30 ticks per second of real time, until the user closes the window or presses Esc. `--seed N` SHALL select both the round and the brains; `--scale` SHALL work as in `--empty`. The farm SHALL keep running after every critter has died.

#### Scenario: Running random critters
- **WHEN** the user runs `farm watch --random`
- **THEN** a window shows 120 critters of 3 species moving in varied ways and bumping instead of overlapping, some eating and most starving, and the program exits with status 0 when the window is closed

#### Scenario: Same seed, same critters
- **WHEN** the user renders two snapshots with `--random`, the same seed and the same tick
- **THEN** the two images are identical

### Requirement: Window fits the screen
By default the watch window SHALL show the whole 2150 × 1200 frame scaled by the largest factor, at most 1.0, that fits the usable area of the desktop while keeping the frame's aspect ratio. `--scale S` SHALL override the factor.

#### Scenario: Large desktop
- **WHEN** the desktop is 5120 × 1440
- **THEN** the window is 2150 × 1200

#### Scenario: Laptop desktop
- **WHEN** the desktop is 1512 × 982
- **THEN** the window keeps the frame's aspect ratio and fits within the desktop with room left for the menu bar and the window title bar

#### Scenario: Explicit scale
- **WHEN** the user runs `farm watch --empty --scale 0.5`
- **THEN** the window is 1075 × 600

### Requirement: Drawn farm
The frame SHALL show, from bottom to top: grass on every ground tile, a decoration layer of plants, the stone courtyard, the fence along the border with open corners, the apples, the critters, then their energy gauges. The decoration layer SHALL be the same in every run, whatever the round seed.

#### Scenario: Same farm for every seed
- **WHEN** two frames of the empty farm are rendered at tick 0 with different round seeds
- **THEN** their pixels are identical everywhere except where apples are drawn

#### Scenario: Critters above apples
- **WHEN** a critter stands on an apple it cannot eat
- **THEN** the critter's sprite is drawn over the apple

### Requirement: Apples on screen
Each apple SHALL be drawn with the apple sprite, centered on its position, at a size that matches its radius.

#### Scenario: Apple count on screen
- **WHEN** a frame is rendered for a world that holds 70 apples
- **THEN** 70 apple sprites are drawn, one at each apple position

### Requirement: Critters on screen
Each living critter SHALL be drawn with its species' sprite (`bird.png`, `rabbit.png`, `mouse.png`), upright, centered on its position and scaled to fit a square as wide as its body (28 units by default), with a small marker on the edge of its body that points along its heading. Dead critters SHALL NOT be drawn.

#### Scenario: One sprite per living critter
- **WHEN** a frame is rendered for a world with 120 critters, 5 of them dead
- **THEN** 115 critter sprites are drawn, each centered on a living critter's position with its species' sprite

#### Scenario: Sprite size
- **WHEN** the critter sprites are loaded with the default configuration
- **THEN** each fits a 28 × 28 square and touches at least two opposite sides of it

### Requirement: Energy gauge
A small semi-transparent bar SHALL be drawn just above each living critter, filled in proportion to its energy as a fraction of its species maximum, and colored from green when full to red when nearly empty. The gauges SHALL be shown by default; pressing `g` in the watch window SHALL hide or show them.

#### Scenario: Gauge follows energy
- **WHEN** a frame is rendered for a critter at full energy and another at a quarter of its maximum
- **THEN** the first gauge is full and green, and the second is filled to a quarter and closer to red than to green

#### Scenario: Toggling the gauges
- **WHEN** the user presses `g` in the watch window, then presses it again
- **THEN** the gauges disappear, then appear again

### Requirement: HUD
The frame SHALL show a small HUD with the current tick, the simulated time in seconds, and the number of apples on the field out of the cap. When the world has critters, the HUD SHALL also show the number of critters alive in each species.

#### Scenario: HUD content
- **WHEN** the window shows a world at tick 60 holding 85 apples with a cap of 110
- **THEN** the HUD reads tick 60, 2.0 s, and 85/110 apples

#### Scenario: HUD with critters
- **WHEN** the window shows a world at tick 60 holding 85 apples with a cap of 110, with 40 birds, 38 rabbits and 40 mice alive
- **THEN** the HUD reads tick 60, 2.0 s, 85/110 apples, bird 40, rabbit 38 and mouse 40

### Requirement: Headless snapshot
`farm snapshot --empty --ticks N --out FILE` and `farm snapshot --random --ticks N --out FILE` SHALL run the farm in that mode for N ticks without opening a window and write the frame at that tick to FILE as a 2150 × 1200 PNG. `--seed` SHALL work as in `watch`. Energy gauges SHALL be shown.

#### Scenario: Writing a snapshot
- **WHEN** the user runs `farm snapshot --empty --ticks 180 --out frame.png`
- **THEN** no window opens, `frame.png` is a 2150 × 1200 PNG showing the farm at tick 180, and the program exits with status 0

#### Scenario: Snapshot with critters
- **WHEN** the user runs `farm snapshot --random --ticks 90 --out frame.png`
- **THEN** no window opens, `frame.png` is a 2150 × 1200 PNG showing the farm and its critters at tick 90, and the program exits with status 0

### Requirement: Missing assets
If an asset file the renderer needs is missing, the program SHALL stop with an error that names the missing file.

#### Scenario: Asset not found
- **WHEN** `assets/apple.png` does not exist and the user runs `farm watch --empty`
- **THEN** the program exits with a non-zero status and an error message that names `assets/apple.png`

#### Scenario: Sprite not found
- **WHEN** `assets/mouse.png` does not exist and the user runs `farm watch --random`
- **THEN** the program exits with a non-zero status and an error message that names `assets/mouse.png`
