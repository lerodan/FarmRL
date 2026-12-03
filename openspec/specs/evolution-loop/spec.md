# evolution-loop Specification

## Purpose

Defines the evolution loop that `farm train` runs (PRD §3 Terms, §6 and §7): the farm as an environment that scores genomes, the fitness, the seed of every round, the first generation, how each generation breeds the next one species by species, what the command prints, and how a run is reproduced from its seed.

## Requirements

### Requirement: The farm as an environment
Given genomes for every species and a list of round seeds, the environment SHALL play one round per seed with those genomes and return every critter's fitness, in genome order, together with each round's results. The evolution loop SHALL reach the farm only through the environment.

#### Scenario: Scoring one generation
- **WHEN** the environment scores 40 genomes per species with one round seed
- **THEN** it returns 120 fitness values, each equal to that critter's ticks alive in the round played with that seed

### Requirement: Fitness
A critter's fitness SHALL be its ticks alive, averaged over the rounds of its generation. A generation SHALL play 1 round by default; the number of rounds per generation SHALL be configurable.

#### Scenario: One round per generation
- **WHEN** a generation plays its default single round
- **THEN** each critter's fitness is its ticks alive in that round

#### Scenario: Two rounds per generation
- **WHEN** a generation plays 2 rounds and a critter lives 300 ticks in the first and 500 in the second
- **THEN** its fitness is 400

### Requirement: Round seeds
Each round SHALL use a seed derived from the run seed, the generation number and the round number. The same three numbers SHALL always give the same seed, and different rounds of a run SHALL get different seeds.

#### Scenario: Seeds of a run
- **WHEN** the round seeds of 3 generations of 2 rounds each are derived for run seed 0, then again
- **THEN** the 6 seeds are all different, both derivations give the same 6 seeds, and run seed 1 gives other seeds

### Requirement: Generation 0
The genomes of generation 0 SHALL be drawn from the run seed, and SHALL be the same random brains that `farm watch --random` shows for that seed.

#### Scenario: Same brains as the random mode
- **WHEN** a run starts with run seed 7
- **THEN** its generation-0 genomes are identical to the random brains drawn for `--random --seed 7`

### Requirement: One genetic algorithm per species
After a generation is scored, each species SHALL breed its next generation with the genetic algorithm, from its own genomes and fitness only, with the parameters of the configuration. Species SHALL NOT interbreed. The genetic algorithm's random choices SHALL be drawn from the run seed, the generation number and the species.

#### Scenario: No interbreeding
- **WHEN** generation 1 is bred without mutation from a generation 0 whose bird genes are all positive and whose other genes are all negative
- **THEN** every gene of every bird in generation 1 is positive, and every gene of every rabbit and mouse is negative

#### Scenario: Elites play again
- **WHEN** generation 1 is bred
- **THEN** the first 2 genomes of each species are the 2 genomes of that species with the highest fitness in generation 0

### Requirement: Training command
`farm train --generations N` SHALL run generations 0 to N−1 without opening a window and print one line per species per generation with: the generation number, the species, the best, mean and median fitness, the mean apples eaten, the deaths by fox and by starvation, and the round length in ticks. `--name` SHALL name the run (default `run`) and `--seed` SHALL set the run seed (default 0). At the end it SHALL print the skill levels (spec `skill-levels`), the rounds played and the time per round.

#### Scenario: Training a few generations
- **WHEN** the user runs `farm train --generations 3 --name demo`
- **THEN** no window opens, the output has 9 stats lines (3 generations × 3 species), then the levels line, then the time per round, and the program exits with status 0

#### Scenario: Invalid generation count
- **WHEN** the user runs `farm train --generations 0`
- **THEN** the program exits with a usage error that names `--generations`

### Requirement: Reproducible runs
Two runs with the same configuration and the same run seed SHALL produce identical metrics and identical generation files.

#### Scenario: Same seed, same run
- **WHEN** two runs of 3 generations are trained with run seed 4
- **THEN** their `metrics.csv` files are identical and their generation files hold identical genomes, fitness, round seeds and round results

#### Scenario: Different seeds, different runs
- **WHEN** two runs of 1 generation are trained with run seeds 4 and 5
- **THEN** their generation-0 genomes differ

### Requirement: Training speed
One default round SHALL run headless in 3 seconds or less on the development machine, so that 300 generations of one round take 15 minutes or less.

#### Scenario: Time per round
- **WHEN** the user trains 10 generations with the default configuration
- **THEN** the time per round printed at the end is 3 s or less
