# Spec Delta

## MODIFIED Requirements

### Requirement: Command-line program
The project SHALL install a `farm` command with subcommands. It SHALL offer `watch`, `snapshot`, `train` and `levels`.

#### Scenario: Help lists the subcommands
- **WHEN** the user runs `farm --help`
- **THEN** the output lists the `watch`, `snapshot`, `train` and `levels` subcommands and exits with status 0

### Requirement: Watch the empty farm
`farm watch --empty` SHALL open a window that runs the farm with apples only, at 30 ticks per second of real time, one tick per frame, until the user closes the window or presses Esc. `--seed N` SHALL select the round seed; the default seed is 0.

#### Scenario: Running the empty farm
- **WHEN** the user runs `farm watch --empty`
- **THEN** a window shows the fenced farm, apples appear over time up to the cap, and the program exits with status 0 when the window is closed

#### Scenario: Missing mode
- **WHEN** the user runs `farm watch` without a mode such as `--empty`, `--random` or `--run`
- **THEN** the program prints a usage error that names the available modes, `--empty`, `--random` and `--run`, and exits with a non-zero status

### Requirement: Drawn farm
The frame SHALL show, from bottom to top: grass on every ground tile, a decoration layer of plants, the stone courtyard, the fence along the border with open corners, the apples, the critters, the foxes, the highlighted critter's ring and sensor lines, the critters' energy gauges, then the stars over the elites. The decoration layer SHALL be the same in every run, whatever the round seed.

#### Scenario: Same farm for every seed
- **WHEN** two frames of the empty farm are rendered at tick 0 with different round seeds
- **THEN** their pixels are identical everywhere except where apples are drawn

#### Scenario: Critters above apples
- **WHEN** a critter stands on an apple it cannot eat
- **THEN** the critter's sprite is drawn over the apple

#### Scenario: Foxes above critters
- **WHEN** a resting fox overlaps a living critter
- **THEN** the fox's sprite is drawn over the critter's

#### Scenario: Stars on top
- **WHEN** a fox overlaps the star over an elite's head
- **THEN** the star is drawn over the fox

## ADDED Requirements

### Requirement: Choosing what to watch
`watch` and `snapshot` SHALL take exactly one of `--empty`, `--random` or `--run DIR`. With `--run`, they SHALL take exactly one of `--gen N`, `--level NAME` or `--best`; without it, those options SHALL be a usage error. NAME SHALL be one of `dumb`, `medium`, `ok`, `good` and `best`.

#### Scenario: Run without a generation
- **WHEN** the user runs `farm watch --run DIR`
- **THEN** the program prints a usage error that names `--gen`, `--level` and `--best`, and exits with a non-zero status

#### Scenario: Generation without a run
- **WHEN** the user runs `farm watch --random --gen 3`
- **THEN** the program prints a usage error that names `--run`, and exits with a non-zero status

#### Scenario: Unknown level
- **WHEN** the user runs `farm watch --run DIR --level great`
- **THEN** the program prints a usage error that names the five levels, and exits with a non-zero status

### Requirement: Watch a saved generation
`farm watch --run DIR --gen N` SHALL open a window that plays the replay of generation N (spec `generation-replay`) at 30 ticks per second of real time, with the saved round seed unless `--seed S` is given. `--gen last` SHALL play the last saved generation. `--scale` SHALL work as in `--empty`. When the round ends, the window SHALL keep its last frame until closed.

#### Scenario: Watching generation 0 and the last one
- **WHEN** the user runs `farm watch --run DIR --gen 0`, then `farm watch --run DIR --gen last`, on a run trained for 50 generations
- **THEN** each window plays its generation's scored round, with the generation number in the HUD, and the program exits with status 0 when the window is closed

### Requirement: Watch a level
`farm watch --run DIR --level NAME` SHALL open a window that plays the replay of that level of the run, like a saved generation, with the level's saved round seed unless `--seed S` is given.

#### Scenario: Watching a level
- **WHEN** the user runs `farm watch --run DIR --level ok` on a run whose `ok` level is generation 25
- **THEN** a window plays generation 25's scored round and the HUD reads `gen 25 (ok)`

### Requirement: Watch the best mix
`farm watch --run DIR --best` SHALL open a window that plays the run's best mix (spec `generation-replay`), with the `best` level's saved round seed unless `--seed S` is given.

#### Scenario: Watching the best mix
- **WHEN** the user runs `farm watch --run DIR --best` on a run trained with the default configuration
- **THEN** a window plays a round of 120 critters in which 6 wear a star, and the HUD reads `best mix`

### Requirement: Stars over the elites
Each living elite of a replay SHALL wear a small gold star centered above its head, above where its energy gauge is drawn, whether or not gauges are shown. Other critters SHALL wear no star, and `--random` and `--empty` SHALL draw no stars.

#### Scenario: Elites of a generation
- **WHEN** a frame of a replayed generation is rendered at tick 0 with the default configuration
- **THEN** 6 stars are drawn, one above each species' 2 elites

#### Scenario: A dead elite
- **WHEN** one of the elites has died
- **THEN** no star is drawn for it, and the other living elites keep theirs

#### Scenario: Random brains
- **WHEN** a frame of `--random` is rendered
- **THEN** no star is drawn

### Requirement: Highlighted critter
When the world has critters, the first living critter of the selected species, in the replay's rank order, SHALL be highlighted with a ring around its body. The first species SHALL be selected at the start. `h` SHALL select the next species; after the last species it SHALL turn the highlight off, and pressing it again SHALL select the first species.

#### Scenario: Top elite at the start
- **WHEN** a replayed generation starts
- **THEN** the highlighted critter is the first species' top elite

#### Scenario: The highlight passes on
- **WHEN** the highlighted top elite dies and its species still has critters alive
- **THEN** the highlight moves to the next living critter of that species in rank order

#### Scenario: Cycling the species
- **WHEN** the user presses `h` four times, starting with birds selected
- **THEN** the highlight goes to the rabbits, then the mice, then is off, then goes back to the birds

#### Scenario: Species wiped out
- **WHEN** every critter of the selected species is dead
- **THEN** no critter is highlighted until another species is selected

### Requirement: Sensor lines
The highlighted critter SHALL have one straight line from its center to each target its sensors read (spec `critter-senses`): its nearest apple, its nearest and second-nearest fox, the nearest point on the fence, and its nearest other critter. Each kind of target SHALL have its own color. An absent target SHALL have no line.

#### Scenario: Lines to every target
- **WHEN** the highlighted critter stands at (1000, 700) with its nearest apple at (1100, 700), the only two foxes at (1000, 500) and (1600, 700), and its nearest other critter at (1000, 750)
- **THEN** lines go from (1000, 700) to the apple, to both foxes, to the fence point (1000, 1150) and to the other critter

#### Scenario: No apples on the field
- **WHEN** the highlighted critter is drawn while the field holds no apples
- **THEN** it has no apple line, and its other lines are drawn

### Requirement: Pause
In the watch window, space SHALL pause the round and space again SHALL resume it. While paused, the window SHALL keep drawing the current tick, and `g` and `h` SHALL still take effect.

#### Scenario: Pausing and resuming
- **WHEN** the user presses space at tick 300, waits, then presses space again
- **THEN** the round stays at tick 300 until the second press, then goes on from tick 301

### Requirement: Playback speed
In the watch window, `+` (also `=` and the keypad `+`) SHALL double the playback speed and `-` (also the keypad `-`) SHALL halve it, between ×0.25 and ×8, starting at ×1, which is 30 ticks per second of real time. Only the number of ticks played per second of real time SHALL change, never the round itself.

#### Scenario: Faster
- **WHEN** the user presses `+` twice
- **THEN** the round plays at ×4, 120 ticks per second of real time when the computer keeps up

#### Scenario: Limits
- **WHEN** the user presses `-` three times from ×1
- **THEN** the speed stays at ×0.25

#### Scenario: Same round at every speed
- **WHEN** the same replay is played at ×1 and at ×8
- **THEN** both reach the same state at every tick and end at the same tick

### Requirement: Restart
In the watch window, `r` SHALL restart the round at tick 0 with the same genomes and seed, also after the round has ended. Pause, speed, gauges and the selected species SHALL stay as they were.

#### Scenario: Restarting a replay
- **WHEN** the user presses `r` at tick 900 of a replayed generation
- **THEN** the round starts again at tick 0 and plays exactly as it did the first time

### Requirement: HUD during replays and playback
When watching a run, the HUD SHALL start with what is playing: `gen N` for a generation, `gen N (NAME)` for a level, or `best mix`. It SHALL show `paused` while playback is paused, and the speed, such as `×2`, when it is not ×1.

#### Scenario: HUD of a level
- **WHEN** the window plays the `good` level, generation 40, at tick 600, paused, at ×2
- **THEN** the HUD starts with `gen 40 (good)`, reads tick 600, and shows `paused` and `×2`

#### Scenario: HUD at normal playback
- **WHEN** the window plays generation 3 at ×1, not paused
- **THEN** the HUD starts with `gen 3` and shows neither `paused` nor a speed

### Requirement: Snapshot of a replay
`farm snapshot` SHALL accept `--run DIR` with `--gen N`, `--level NAME` or `--best`, and `--seed`, as `watch` does, and write the frame of that replay at tick T, or at the round's last tick if it ends first, with the stars and with the first species' highlighted critter and its sensor lines.

#### Scenario: Snapshot of a generation
- **WHEN** the user runs `farm snapshot --run DIR --gen last --ticks 300 --out frame.png`
- **THEN** no window opens, `frame.png` is a 2150 × 1200 PNG of the last generation's replay at tick 300, and the program exits with status 0
