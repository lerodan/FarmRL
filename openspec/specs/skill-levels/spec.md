# skill-levels Specification

## Purpose

Defines the five skill levels of a training run (`dumb`, `medium`, `ok`, `good` and `best`): which generation each level is, how the middle levels follow the run's learning progress, the files that keep them after the rest of the run is deleted, and the command that chooses them.

## Requirements

### Requirement: Five levels
A run SHALL have five skill levels, in this order: `dumb`, `medium`, `ok`, `good` and `best`. Each level SHALL be one finished generation of the run, with all of its genomes. Two levels MAY be the same generation.

#### Scenario: A run of one generation
- **WHEN** the levels of a run that finished only generation 0 are chosen
- **THEN** all five levels are generation 0

### Requirement: The first and the last level
`dumb` SHALL be generation 0, whose brains are random. `best` SHALL be the last finished generation, whose elites are the genomes in `best.npz`.

#### Scenario: Ends of a run
- **WHEN** the levels of a run that finished generations 0 to 49 are chosen
- **THEN** `dumb` is generation 0 and `best` is generation 49

### Requirement: Middle levels follow the learning progress
For each species, with M(g) its mean fitness in generation g and S(g) the mean of M over the generations within 4 of g, progress SHALL be (S(g) − M(0)) / (S(last) − M(0)). A generation's progress SHALL be the mean over the species with S(last) > M(0). `medium`, `ok` and `good` SHALL be the first generations whose progress reaches 0.25, 0.5 and 0.75.

#### Scenario: Learning that levels off
- **WHEN** a run of 51 generations has every species' mean fitness grow by 10 per generation, from 100 at generation 0 to 400 at generation 30, then stay at 400
- **THEN** `medium` is generation 8, `ok` is generation 15 and `good` is generation 23, while `best` is generation 50

#### Scenario: A species that does not learn
- **WHEN** the same run has the mouse's mean fitness stay at 300 in every generation
- **THEN** the mouse is left out of the progress, and the levels are the same as in "Learning that levels off"

### Requirement: Middle levels when nothing is learned
When no species has S(last) > M(0), `medium`, `ok` and `good` SHALL be 25%, 50% and 75% of the last generation number, rounded to the nearest generation.

#### Scenario: Flat run
- **WHEN** a run of 41 generations has every species' mean fitness stay at 300
- **THEN** `medium` is generation 10, `ok` is generation 20 and `good` is generation 30

### Requirement: Level files
The levels SHALL be saved in the run directory as `levels/1_dumb.npz`, `levels/2_medium.npz`, `levels/3_ok.npz`, `levels/4_good.npz` and `levels/5_best.npz`. Each SHALL hold the same data as its generation file: the generation number, every species' genomes as they played and their fitness, the round seeds, and the round results.

#### Scenario: A level is a copy of its generation
- **WHEN** a run of 3 generations finishes training
- **THEN** `levels/` holds the five level files, and `levels/5_best.npz` holds the same generation number, genomes, fitness, round seeds and round results as `generations/gen_0002.npz`

#### Scenario: Levels outlive the generation files
- **WHEN** the `generations/` folder of a run is deleted
- **THEN** every level can still be loaded and replayed from its level file and `config.json`

### Requirement: Training writes the levels
When `farm train` ends, whether it finished or was interrupted after at least one finished generation, it SHALL choose the levels from the finished generations, write the level files, and print one line naming the generation of each level, such as `levels: dumb 0, medium 8, ok 15, good 23, best 50`.

#### Scenario: Levels of an interrupted run
- **WHEN** the user interrupts `farm train --generations 100` during generation 5
- **THEN** the level files are written from generations 0 to 4, and `levels/5_best.npz` holds generation 4

### Requirement: Levels command
`farm levels --run DIR` SHALL choose the levels of a run from its `metrics.csv` and generation files, replace any level files the run already has, print the levels line, and exit with status 0. It SHALL NOT open a window.

#### Scenario: Levels for a run trained before levels existed
- **WHEN** the user runs `farm levels --run DIR` on a run of 50 generations that has no `levels/` folder
- **THEN** `DIR/levels/` holds the five level files, the output names the generation of each level, and the program exits with status 0

### Requirement: Levels chosen by hand
`farm levels --run DIR --gens A,B,C,D,E` SHALL make generations A to E the levels `dumb` to `best`, in that order. Each value SHALL be a saved generation number or `last`. If any value is not a saved generation, the program SHALL exit with a non-zero status and an error that names it, and change no file.

#### Scenario: Picking the levels by hand
- **WHEN** the user runs `farm levels --run DIR --gens 0,5,12,30,last` on a run of 50 generations
- **THEN** the levels are generations 0, 5, 12, 30 and 49

#### Scenario: A generation that is not saved
- **WHEN** the user runs `farm levels --run DIR --gens 0,5,12,30,80` on a run of 50 generations
- **THEN** the program exits with a non-zero status, the error names generation 80, and the run's existing level files are unchanged
