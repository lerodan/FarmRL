# training-runs Specification

## Purpose

Defines the directory a training run writes and what each of its files holds (PRD §7): the configuration, the metrics, every generation and the best genomes. Later slices read these files to replay any generation, evaluate it, chart the run and present the best critters.

## Requirements

### Requirement: Run directory
`farm train` SHALL create a new directory `runs/<timestamp>_<name>/`, with the local start time as `YYYYMMDD-HHMMSS`, holding `config.json`, `metrics.csv`, `generations/`, `best.npz` and `levels/` (spec `skill-levels`), and print its path when it starts. `--runs-dir` SHALL replace `runs/` as the parent directory. If the directory already exists, the program SHALL stop with an error and change nothing.

#### Scenario: A new run
- **WHEN** the user runs `farm train --generations 2 --name demo` at 14:30:05 on 2 December 2026
- **THEN** the directory `runs/20261202-143005_demo/` holds `config.json`, `metrics.csv`, `generations/gen_0000.npz`, `generations/gen_0001.npz`, `best.npz` and the five level files in `levels/`

#### Scenario: Run directory already exists
- **WHEN** a run is started whose directory already exists
- **THEN** the program exits with a non-zero status and an error that names the directory, and the existing files are unchanged

### Requirement: Configuration file
`config.json` SHALL hold every parameter of the configuration used, plus the run seed, the number of generations requested and the run name. Loading the configuration from it SHALL give a configuration equal to the one used.

#### Scenario: Reading the configuration back
- **WHEN** a run's configuration is loaded from its `config.json`
- **THEN** it equals the configuration the run used, and the run seed, generation count and name are the ones given to `farm train`

### Requirement: Metrics file
`metrics.csv` SHALL have the header `generation,species,best_fitness,mean_fitness,median_fitness,mean_apples,caught,starved,round_ticks` and one row per generation per species, in generation order, then species order. When a generation plays more than one round, deaths and round length SHALL be the mean per round.

#### Scenario: Rows of a run
- **WHEN** a run of 2 generations finishes
- **THEN** `metrics.csv` has the header and 6 rows, and each row's best, mean and median fitness are the maximum, mean and median of that species' fitness in that generation's file

### Requirement: Generation files
Every generation SHALL be saved as `generations/gen_XXXX.npz`, with the generation number in 4 digits. It SHALL hold each species' genomes as they played (40 × 306 32-bit numbers by default) and their fitness, the round seeds, and, per round, every critter's ticks alive, apples eaten and outcome.

#### Scenario: A generation file is enough to replay it
- **WHEN** the genomes and the first round seed of a saved generation are used to play a round headless
- **THEN** every critter's ticks alive, apples eaten and outcome equal those saved for that round

### Requirement: Best genomes
`best.npz` SHALL hold, for each species, the elites of the last finished generation: its top genomes by that generation's ranking (2 by default), with their fitness and the generation number.

#### Scenario: Best of the last generation
- **WHEN** a run of 3 generations finishes
- **THEN** `best.npz` holds, for each species, 2 genomes from generation 2 with the highest fitness of that species, and generation number 2

### Requirement: Saved as they finish
After each generation, its rows in `metrics.csv`, its generation file and `best.npz` SHALL be written before the next generation starts. When the user interrupts `farm train`, the program SHALL keep every finished generation, say how many finished, and exit with a non-zero status.

#### Scenario: Interrupting a run
- **WHEN** the user interrupts `farm train --generations 100` during generation 5
- **THEN** generations 0 to 4 are saved with their metrics rows and `best.npz` holds generation 4's elites, the output says that 5 generations finished, and the exit status is not 0

### Requirement: Loading a run
The program SHALL offer one call that opens a run directory and gives its configuration, run seed and name, any saved generation (genomes, fitness, round seeds and round results), and its best genomes. A generation SHALL be available when its generation file exists or, if not, when one of the run's level files holds it, and the run SHALL list its available generations.

#### Scenario: Loading a saved generation
- **WHEN** a run of 2 generations is loaded and its generation 1 is read
- **THEN** the genomes, fitness and round seeds equal those that generation 1 played with and produced

#### Scenario: A generation kept only as a level
- **WHEN** a run of 4 generations has the levels 0, 1, 1, 3 and 3, and its `generations/` folder is deleted
- **THEN** the run lists generations 0, 1 and 3 as available, and reading generation 3 gives the same genomes, fitness, round seeds and round results as before the deletion

#### Scenario: A generation kept nowhere
- **WHEN** the same run is read for generation 2
- **THEN** generation 2 is not available

### Requirement: Runs saved with a removed parameter
A saved configuration whose `render` section holds `decoration_density`, a parameter that no longer exists, SHALL load as if the parameter were absent. Any other unknown parameter SHALL still fail to load, with an error that names it.

#### Scenario: A run saved with the decoration density
- **WHEN** a saved configuration whose `render` section holds `decoration_density` 0.15 is loaded
- **THEN** it loads, and equals the same configuration saved without that parameter

#### Scenario: The reference run
- **WHEN** the configuration of `reference/` is loaded from its `config.json`, which holds `render.decoration_density`
- **THEN** it equals the default configuration

#### Scenario: Another unknown parameter
- **WHEN** a saved configuration whose `render` section holds `decoration_size` is loaded
- **THEN** loading fails with an error that names `render.decoration_size`
