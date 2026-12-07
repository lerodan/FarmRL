# reference-run Specification

## Purpose

Defines the reference run: the one tuned training run that the repository keeps in `reference/` for the brain view, the videos, the charts and the presentation, what it holds, and the success criteria from the PRD that it meets.

## Requirements

### Requirement: Reference run contents
The repository SHALL keep a reference run in `reference/`: the `config.json`, `metrics.csv`, `best.npz` and five level files (`levels/`) of one `farm train` run of about 300 generations, trained with the default configuration and no `--set` overrides, plus `eval.csv`, written by `farm eval` on that run with its default generations and seeds. Its `generations/` folder SHALL hold only generations 10 and 50, the milestones that no level file holds.

#### Scenario: Files of the reference run
- **WHEN** the repository is cloned
- **THEN** `reference/` holds `config.json`, `metrics.csv`, `best.npz`, `eval.csv`, `levels/1_dumb.npz` to `levels/5_best.npz`, and `generations/gen_0010.npz` and `generations/gen_0050.npz`, and no other generation file

### Requirement: Reference run matches the code
The configuration in `reference/config.json` SHALL equal the program's default configuration, and the reference run's `best` level, replayed with its saved round seed, SHALL reproduce its saved results. When a later change breaks either, the reference run SHALL be trained again.

#### Scenario: Same configuration as the defaults
- **WHEN** `reference/config.json` is read
- **THEN** its configuration equals the default configuration

#### Scenario: The best level still replays
- **WHEN** the `best` level of the reference run is replayed headless with its saved round seed
- **THEN** every critter's ticks alive, apples eaten and outcome equal those saved in the level file

### Requirement: Reference run can be watched and evaluated
The reference run SHALL be usable as a run directory without its other generation files: `farm watch` and `farm snapshot` with `--run reference` and `--best`, any `--level`, `--gen 0`, `--gen 10`, `--gen 50` or `--gen last`, `farm eval --run reference`, `farm record --run reference --milestones --grid` and `farm plot --run reference`.

#### Scenario: Watching the reference run
- **WHEN** the user runs `farm watch --run reference --best` on a fresh clone
- **THEN** a window plays the best mix of the reference run

#### Scenario: Evaluating the reference run
- **WHEN** the user runs `farm eval --run reference --out other.csv`
- **THEN** `other.csv` is byte-identical to `reference/eval.csv`

#### Scenario: Media from a fresh clone
- **WHEN** the user runs `farm record --run reference --milestones --grid` and `farm plot --run reference` on a fresh clone with ffmpeg installed
- **THEN** both succeed, and the charts written are byte-identical to those committed in `presentation/assets/charts/`

### Requirement: Criterion S1, learning
In `reference/eval.csv`, measured on 10 evaluation seeds, the mean lifetime of the reference run's last generation SHALL be at least 3 times that of its generation 0, for every species.

#### Scenario: Every species lives 3 times longer
- **WHEN** `reference/eval.csv` is read
- **THEN** for the bird, the rabbit and the mouse, the last generation's mean lifetime divided by generation 0's is 3 or more

### Requirement: Criterion S2, visible behavior
Watching the reference run's `best` level, a viewer SHALL be able to see critters steer toward apples and turn away from approaching foxes.

#### Scenario: Watching the final generation
- **WHEN** the user watches `farm watch --run reference --level best`, then `--level dumb`
- **THEN** the user confirms that in the `best` level critters go for apples and turn away from foxes, unlike in `dumb`

### Requirement: Milestone generations match the run
The generation files of generations 10 and 50 in `reference/generations/` SHALL be those the reference run's training wrote: their fitness SHALL agree with the run's `metrics.csv`, and each, replayed with its saved round seed, SHALL reproduce its saved results.

#### Scenario: Fitness agrees with the metrics
- **WHEN** `reference/generations/gen_0010.npz` and `gen_0050.npz` are read
- **THEN** for each species, the best, mean and median of its saved fitness equal that generation's row in `reference/metrics.csv`

#### Scenario: The milestones still replay
- **WHEN** generation 10 or 50 of the reference run is replayed headless with its saved round seed
- **THEN** every critter's ticks alive, apples eaten and outcome equal those saved in its generation file
