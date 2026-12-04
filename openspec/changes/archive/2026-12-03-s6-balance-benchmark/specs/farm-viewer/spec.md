# Spec Delta

## MODIFIED Requirements

### Requirement: Command-line program
The project SHALL install a `farm` command with subcommands. It SHALL offer `watch`, `snapshot`, `train`, `levels` and `eval`.

#### Scenario: Help lists the subcommands
- **WHEN** the user runs `farm --help`
- **THEN** the output lists the `watch`, `snapshot`, `train`, `levels` and `eval` subcommands and exits with status 0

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
