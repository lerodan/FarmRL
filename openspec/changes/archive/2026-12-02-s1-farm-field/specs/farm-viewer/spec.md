# Spec Delta

## Purpose

Defines the `farm` command-line program and what it shows on screen or writes to disk: the farm drawn with its assets, the apples, the HUD, the watch window that fits the screen, and headless snapshots.

## ADDED Requirements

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
- **WHEN** the user runs `farm watch` without a mode such as `--empty`
- **THEN** the program prints a usage error that names the available modes and exits with a non-zero status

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
The frame SHALL show, from bottom to top: grass on every ground tile, a decoration layer of plants, the stone courtyard, the fence along the border with open corners, then the apples. The decoration layer SHALL be the same in every run, whatever the round seed.

#### Scenario: Same farm for every seed
- **WHEN** two frames are rendered at tick 0 with different round seeds
- **THEN** their pixels are identical everywhere except where apples are drawn

### Requirement: Apples on screen
Each apple SHALL be drawn with the apple sprite, centered on its position, at a size that matches its radius.

#### Scenario: Apple count on screen
- **WHEN** a frame is rendered for a world that holds 70 apples
- **THEN** 70 apple sprites are drawn, one at each apple position

### Requirement: HUD
The frame SHALL show a small HUD with the current tick, the simulated time in seconds, and the number of apples on the field out of the cap.

#### Scenario: HUD content
- **WHEN** the window shows a world at tick 60 holding 85 apples with a cap of 110
- **THEN** the HUD reads tick 60, 2.0 s, and 85/110 apples

### Requirement: Headless snapshot
`farm snapshot --empty --ticks N --out FILE` SHALL run the farm for N ticks without opening a window and write the frame at that tick to FILE as a 2150 × 1200 PNG. `--seed` SHALL work as in `watch`.

#### Scenario: Writing a snapshot
- **WHEN** the user runs `farm snapshot --empty --ticks 180 --out frame.png`
- **THEN** no window opens, `frame.png` is a 2150 × 1200 PNG showing the farm at tick 180, and the program exits with status 0

### Requirement: Missing assets
If an asset file the renderer needs is missing, the program SHALL stop with an error that names the missing file.

#### Scenario: Asset not found
- **WHEN** `assets/apple.png` does not exist and the user runs `farm watch --empty`
- **THEN** the program exits with a non-zero status and an error message that names `assets/apple.png`
