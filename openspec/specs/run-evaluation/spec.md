# run-evaluation Specification

## Purpose

Defines `farm eval`, which measures how well the generations of a training run survive on a fixed set of evaluation rounds, so that generations of any run can be compared fairly and PRD success criterion S1 (final mean lifetime at least 3× that of generation 0, for every species) can be checked.

## Requirements

### Requirement: Evaluation command
`farm eval --run DIR` SHALL evaluate generations of the run without opening a window. `--gens` SHALL list the generations, comma-separated, as numbers or `last` (default `0,last`); `--seeds N` SHALL set the number of evaluation seeds (default 10). Each listed generation SHALL play one round per evaluation seed, alone on the farm, with all of its genomes and the run's own configuration.

#### Scenario: Evaluating the first and the last generation
- **WHEN** the user runs `farm eval --run DIR --seeds 2` on a run that saved generations 0 to 2
- **THEN** no window opens, generations 0 and 2 each play 2 rounds, the output has one row per species for each of the two generations, and the program exits with status 0

#### Scenario: A run trained with other parameters
- **WHEN** a run trained with 3 foxes is evaluated
- **THEN** every evaluation round has 3 foxes

### Requirement: Evaluation seeds
The evaluation seeds SHALL be the first N seeds of one fixed sequence, the same for every run and every generation, drawn from a stream separate from the round seeds that training uses.

#### Scenario: Same rounds for every run
- **WHEN** two runs trained with different run seeds are each evaluated with `--seeds 3`
- **THEN** both are evaluated on the same 3 round seeds

#### Scenario: More seeds extend the list
- **WHEN** a run is evaluated with `--seeds 3`, then with `--seeds 5`
- **THEN** the first 3 seeds of the second evaluation are the 3 seeds of the first

#### Scenario: Not a training round
- **WHEN** the 10 default evaluation seeds are compared with the round seeds of generations 0 to 299 of run seed 0
- **THEN** none of them is equal

### Requirement: Evaluation metrics
For each listed generation and each species, the evaluation SHALL report the mean lifetime in seconds, averaged over every critter of the species in every round, and its standard deviation across seeds (of the per-round means), the apples eaten per critter, and per round the critters caught, starved and alive at the end, and the mean round length. A critter alive at the end of a round SHALL count its ticks alive up to that end.

#### Scenario: Metrics from the rounds played
- **WHEN** a generation is evaluated on 2 seeds
- **THEN** each reported value equals the one computed from the two round results of that generation's genomes with those two seeds

#### Scenario: Same round as a replay
- **WHEN** generation G of a run is evaluated, and the user also watches `farm watch --run DIR --gen G --seed S` with S the first evaluation seed
- **THEN** the evaluation's first round of generation G and the watched round give every critter the same ticks alive, apples eaten and outcome

### Requirement: Improvement and criterion S1
When two or more generations are listed, the evaluation SHALL print, for each species, its improvement: the mean lifetime of the last listed generation divided by that of the first, and whether it meets the 3× of criterion S1. It SHALL then print one line saying whether the criterion is met for every species, naming the species that miss it. With one generation listed, it SHALL print no improvement.

#### Scenario: A species that meets the criterion
- **WHEN** a species lives 12.0 s on average in the first listed generation and 39.0 s in the last
- **THEN** its improvement reads ×3.25 and is marked as meeting the criterion

#### Scenario: A species that misses it
- **WHEN** every species improves by 3× or more except the bird, at ×2.1
- **THEN** the last line says the criterion is not met and names the bird

#### Scenario: One generation
- **WHEN** the user runs `farm eval --run DIR --gens 5`
- **THEN** the output has the rows of generation 5 and no improvement lines

### Requirement: Evaluation file
`--out FILE` SHALL also write the evaluation as CSV: one row per listed generation per species, with the generation, the species, the number of seeds, the mean lifetime and its standard deviation in ticks, the apples eaten per critter, the critters caught, starved and alive at the end per round, and the mean round length in ticks.

#### Scenario: Writing the evaluation
- **WHEN** the user runs `farm eval --run DIR --seeds 2 --out eval.csv` on a run of 3 species
- **THEN** `eval.csv` has a header and 6 rows, and its values match the printed ones

### Requirement: Reproducible evaluations
Evaluating the same generations of the same run with the same number of seeds SHALL give identical results.

#### Scenario: Same evaluation twice
- **WHEN** a run is evaluated twice with `--out`
- **THEN** the two files are byte-identical

### Requirement: Evaluations that cannot run
The evaluation SHALL fail with an error and a non-zero status, before playing any round, when the directory is not a run, or when a listed generation is not available (the error names it and the generations available). `--seeds` below 1 SHALL be a usage error.

#### Scenario: Generation not available
- **WHEN** the user runs `farm eval --run DIR --gens 0,80` on a run that saved generations 0 to 49
- **THEN** no round is played, the error names generation 80 and the available range 0 to 49, and the program exits with a non-zero status

#### Scenario: No seeds
- **WHEN** the user runs `farm eval --run DIR --seeds 0`
- **THEN** the program prints a usage error that names `--seeds` and exits with a non-zero status
