# farm-viewer Specification

## Purpose

Defines the `farm` command-line program and what it shows on screen or writes to disk: the farm drawn with its assets, the apples, the HUD, the watch window that fits the screen, and headless snapshots.

## Requirements

### Requirement: Command-line program
The project SHALL install a `farm` command with subcommands. It SHALL offer `watch`, `snapshot`, `train`, `levels`, `eval`, `record` and `plot`.

#### Scenario: Help lists the subcommands
- **WHEN** the user runs `farm --help`
- **THEN** the output lists the `watch`, `snapshot`, `train`, `levels`, `eval`, `record` and `plot` subcommands and exits with status 0

### Requirement: Watch the empty farm
`farm watch --empty` SHALL open a window that runs the farm with apples only, at 30 ticks per second of real time, one tick per frame, until the user closes the window or presses Esc. `--seed N` SHALL select the round seed; the default seed is 0.

#### Scenario: Running the empty farm
- **WHEN** the user runs `farm watch --empty`
- **THEN** a window shows the fenced farm, apples appear over time up to the cap, and the program exits with status 0 when the window is closed

#### Scenario: Missing mode
- **WHEN** the user runs `farm watch` without a mode such as `--empty`, `--random` or `--run`
- **THEN** the program prints a usage error that names the available modes, `--empty`, `--random` and `--run`, and exits with a non-zero status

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

### Requirement: Window fits the screen
By default the watch window SHALL show the whole 2150 × 1200 frame scaled by the largest factor, at most 1.0, that fits the usable area of the desktop while keeping the frame's aspect ratio. `--scale S` SHALL override the factor. When the window holds the brain view's side panel (spec `brain-view`), it SHALL be wider by the panel, scaled by the same factor; otherwise its size SHALL not depend on the brain view.

#### Scenario: Large desktop
- **WHEN** the desktop is 5120 × 1440
- **THEN** the window is 2150 × 1200

#### Scenario: Large desktop with the side panel
- **WHEN** the desktop is 5120 × 1440 and the window opens with the brain view on
- **THEN** the window is 2910 × 1200

#### Scenario: Laptop desktop
- **WHEN** the desktop is 1512 × 982
- **THEN** the window keeps the frame's aspect ratio and fits within the desktop with room left for the menu bar and the window title bar

#### Scenario: Explicit scale
- **WHEN** the user runs `farm watch --empty --scale 0.5`
- **THEN** the window is 1075 × 600

### Requirement: Drawn farm
The frame SHALL show, from bottom to top: the farm background and its gate (requirements "Farm background" and "The gate opens for each fox"), the apples, the critters, the foxes, the highlighted critter's ring and sensor lines, the critters' energy gauges, then the stars over the elites. Each apple, critter and fox SHALL sit on its own shadow (requirement "Shadows under the sprites"). The background SHALL be the same in every run, whatever the round seed.

#### Scenario: Same farm for every seed
- **WHEN** two frames of the empty farm are rendered at tick 0 with different round seeds
- **THEN** their pixels are identical everywhere except where apples and their shadows are drawn

#### Scenario: Critters above apples
- **WHEN** a critter stands on an apple it cannot eat
- **THEN** the critter's sprite is drawn over the apple

#### Scenario: Foxes above critters
- **WHEN** a resting fox overlaps a living critter
- **THEN** the fox's sprite is drawn over the critter's

#### Scenario: Stars on top
- **WHEN** a fox overlaps the star over an elite's head
- **THEN** the star is drawn over the fox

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

### Requirement: Foxes on screen
Each fox on the field SHALL be drawn with `fox.png`, upright, centered on its position and scaled to fit a square as wide as its body (40 units by default), from the tick it arrives, including while it stands in an opening. A fox that has not arrived SHALL NOT be drawn. Foxes SHALL have no heading marker and no energy gauge.

#### Scenario: Foxes at the start
- **WHEN** a frame is rendered for a world with the default configuration at tick 0
- **THEN** no fox sprite is drawn

#### Scenario: The first fox in the gate
- **WHEN** a frame is rendered for a world with the default configuration at tick 90
- **THEN** one fox sprite is drawn, centered on the gate's center (1075, 1175)

#### Scenario: Foxes at the start of an older run
- **WHEN** a frame is rendered at tick 0 for a world with `foxes.entry` set to `corners`
- **THEN** 4 fox sprites are drawn, centered on the four corner openings

#### Scenario: Fox sprite size
- **WHEN** the fox sprite is loaded with the default configuration
- **THEN** it fits a 40 × 40 square and touches at least two opposite sides of it

### Requirement: Energy gauge
A small semi-transparent bar SHALL be drawn just above each living critter, filled in proportion to its energy as a fraction of its species maximum, and colored from green when full to red when nearly empty. The gauges SHALL be shown by default; pressing `g` in the watch window SHALL hide or show them.

#### Scenario: Gauge follows energy
- **WHEN** a frame is rendered for a critter at full energy and another at a quarter of its maximum
- **THEN** the first gauge is full and green, and the second is filled to a quarter and closer to red than to green

#### Scenario: Toggling the gauges
- **WHEN** the user presses `g` in the watch window, then presses it again
- **THEN** the gauges disappear, then appear again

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
- **WHEN** the user runs `farm snapshot --random --ticks 6000 --out frame.png`
- **THEN** `frame.png` shows the farm at the tick the round ended, at or before tick 5400, and the program exits with status 0

### Requirement: Missing assets
If an asset file the renderer needs is missing, the program SHALL stop with an error that names the missing file.

#### Scenario: Asset not found
- **WHEN** `assets/apple.png` does not exist and the user runs `farm watch --empty`
- **THEN** the program exits with a non-zero status and an error message that names `assets/apple.png`

#### Scenario: Sprite not found
- **WHEN** `assets/mouse.png` does not exist and the user runs `farm watch --random`
- **THEN** the program exits with a non-zero status and an error message that names `assets/mouse.png`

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

### Requirement: Watching until every critter is dead
`watch` and `snapshot` SHALL accept `--until-all-dead` with `--random` or `--run`. The round SHALL then have no tick cap and SHALL not end while any critter is alive. Until the tick its usual round would have ended, it SHALL play exactly as without the option. When it ends, the HUD SHALL say that no critters are left. With `--empty`, the option SHALL be a usage error.

#### Scenario: The same round, further
- **WHEN** the user watches the last generation of a run with `--until-all-dead`
- **THEN** every critter and fox moves as without the option until the tick that round would have ended, and the round goes on until no critter is alive

#### Scenario: Snapshot after the usual end
- **WHEN** the user runs `farm snapshot --random --until-all-dead --ticks 100000 --out frame.png`
- **THEN** `frame.png` shows the farm at the tick the last critter died, later than the tick the round ends without the option

#### Scenario: HUD when no critter is left
- **WHEN** a round played until every critter is dead ends
- **THEN** the HUD says the round is over because no critters are left

#### Scenario: Nothing to wait for
- **WHEN** the user runs `farm watch --empty --until-all-dead`
- **THEN** the program prints a usage error that names `--until-all-dead`, and exits with a non-zero status

### Requirement: Farm background
The background SHALL show a lawn painted without a tile grid over the whole world, the courtyard as one dirt patch with rounded corners, and a wooden fence along the border, closed at the corners, with the gate's posts around its opening in the middle of the bottom fence. With `foxes.entry` set to `corners`, the fence SHALL leave the four corner openings clear instead. The background SHALL darken slightly toward its edges.

#### Scenario: Dirt courtyard on a green lawn
- **WHEN** the background is rendered with the default configuration
- **THEN** the pixel at the courtyard's center, (1075, 600), is dirt colored, with more red than green, and the pixel at (400, 600), on the lawn, is green, with more green than red

#### Scenario: Fence on every side
- **WHEN** the background is rendered with the default configuration
- **THEN** wooden fence runs along the top, left and right sides from one corner to the next, and along the bottom side from each corner to the gate

#### Scenario: Gate in the middle of the bottom fence
- **WHEN** the background is rendered with the default configuration
- **THEN** the gate is centered on x = 1075 and lies within the bottom row of tiles, between y = 1100 and y = 1200

#### Scenario: Closed corners
- **WHEN** the background is rendered with the default configuration
- **THEN** fence is drawn over the center of every corner tile, (25, 25), (2125, 25), (25, 1175) and (2125, 1175)

#### Scenario: Corner openings of an older run
- **WHEN** the background is rendered with `foxes.entry` set to `corners`
- **THEN** no fence is drawn over the center of any corner opening, and the lawn shows there

### Requirement: The gate opens for each fox
The gate SHALL be closed, except that it SHALL open before each fox arrives in it, stay open while the fox walks in, and close after. Foxes that arrive close together, such as the first foxes, SHALL find it open all along. Its state SHALL depend only on the tick and on the ticks at which foxes arrive. With `foxes.entry` set to `corners`, and on the empty farm, it SHALL stay closed.

#### Scenario: Closed at the start
- **WHEN** a frame is rendered for a world with the default configuration at tick 0
- **THEN** the gate is drawn closed

#### Scenario: Open for the first foxes
- **WHEN** frames are rendered for a world with the default configuration at every tick from 90 to 180
- **THEN** the gate is drawn fully open in every one, while the first four foxes come in

#### Scenario: Closed between new foxes
- **WHEN** frames are rendered for a world with the default configuration at ticks 600 and 690
- **THEN** the gate is drawn closed at tick 600 and fully open at tick 690, when the fifth fox arrives

#### Scenario: The same gate in a snapshot
- **WHEN** a round is played to tick 150 in the watch window and, separately, written by `farm snapshot` at tick 150
- **THEN** both frames show the gate in the same state

#### Scenario: Closed for an older run
- **WHEN** frames are rendered for a world with `foxes.entry` set to `corners` at every tick from 0 to 700
- **THEN** the gate is drawn closed in every one

### Requirement: Shadows under the sprites
Each apple, each living critter and each fox SHALL be drawn over a soft, dark, semi-transparent shadow, centered horizontally on it and lower than its center. A sprite's shadow SHALL be drawn before the sprites of its own kind, so a sprite is never covered by a shadow of its own kind. Dead critters SHALL cast no shadow.

#### Scenario: Shadow under a critter
- **WHEN** a frame shows a single living critter on the lawn, away from apples and foxes
- **THEN** the lawn just below the critter's sprite is darker than in the same frame without the critter

#### Scenario: No shadow for a dead critter
- **WHEN** a frame is rendered for a world in which one critter has died, with nothing else near where it stood
- **THEN** the background shows unchanged where it stood: neither its sprite nor its shadow is drawn

#### Scenario: Shadows do not cover sprites of their kind
- **WHEN** one critter stands just above another, so that the upper one's shadow falls where the lower one stands
- **THEN** the lower critter's sprite is drawn over that shadow, not under it
