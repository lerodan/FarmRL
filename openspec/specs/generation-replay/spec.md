# generation-replay Specification

## Purpose

Defines how a round to watch is built from a training run: a saved generation, one of the run's skill levels, or the best mix of every level. It also covers which seed the round uses, which critters are the generation's elites, the rank order the highlight follows, and how a replay reproduces the training results.

## Requirements

### Requirement: The run's own configuration
A replay SHALL play with the configuration saved in the run's `config.json`, not with the current defaults.

#### Scenario: Run trained with other parameters
- **WHEN** a run trained with 3 foxes is replayed after the default fox count has changed to 4
- **THEN** the replayed round has 3 foxes

### Requirement: Replaying a generation
A replay of generation N SHALL play one round with the genomes of generation N as they played, in genome order, and by default with the generation's first saved round seed. `last` SHALL name the last available generation. A generation kept only as a level SHALL replay the same way.

#### Scenario: Same deaths at the same ticks
- **WHEN** generation 1 of a run is replayed with its saved seed and played headless to the end of the round
- **THEN** every critter's ticks alive, apples eaten and outcome equal those saved for the generation's first round

#### Scenario: The last generation
- **WHEN** generation `last` of a run that saved generations 0 to 49 is replayed
- **THEN** the replay plays generation 49

#### Scenario: A run without its generation files
- **WHEN** generation `last` of a run whose `generations/` folder was deleted, and whose `best` level is generation 49, is replayed
- **THEN** the replay plays generation 49 from the level file, with the same elites and the same round as before the deletion

### Requirement: Replaying a level
A replay of a level SHALL play one round with the genomes saved in that level's file, by default with its first saved round seed, and SHALL need only the level file and `config.json`.

#### Scenario: A level reproduces its generation
- **WHEN** the `best` level of a run whose `generations/` folder was deleted is replayed with its saved seed and played headless to the end of the round
- **THEN** every critter's ticks alive, apples eaten and outcome equal those saved for that generation's first round

### Requirement: Replaying with another seed
When a seed is given, a replay SHALL play the same genomes with that round seed instead of the saved one.

#### Scenario: Another round for the same brains
- **WHEN** generation 1 of a run is replayed once with its saved seed and once with another seed
- **THEN** both rounds have the same genomes, and their results differ

### Requirement: Elites of a replayed generation
The elites of a replayed generation or level SHALL be, for each species, its top genomes in that generation's ranking (2 by default): the same ranking, ties broken the same way, that the genetic algorithm used to breed the next generation.

#### Scenario: Elites play again in the next generation
- **WHEN** generation 1 of a run of 3 generations is replayed
- **THEN** the genomes of its elites, in rank order, equal the first 2 genomes of each species in generation 2

#### Scenario: Elites of the last generation
- **WHEN** the last generation of a run is replayed
- **THEN** the genomes of its elites equal, species by species, the genomes in `best.npz`

### Requirement: Rank order of a replay
Every critter of a replay SHALL have a rank within its species. In a replayed generation or level, it SHALL be the generation's ranking, elites first. With random brains (`--random`), it SHALL be genome order.

#### Scenario: Top elite first
- **WHEN** a generation is replayed
- **THEN** the first critter of each species in rank order is the species' top elite, the genome the next generation holds first

### Requirement: The best mix
The best mix SHALL be one round in which each species fields critters from all five levels. The `dumb`, `medium`, `ok` and `good` levels SHALL each give per_species / 5 of its critters, rounded down, and `best` the rest, starting with its elites. Every other critter SHALL be drawn at random from its level, with the same draw each time for the same run.

#### Scenario: Eight from each level
- **WHEN** the best mix of a run trained with the default configuration is built
- **THEN** each species has 40 critters: 8 from each level, where the 8 from `best` are its 2 elites and 6 others of that generation, none repeated

#### Scenario: Same mix every time
- **WHEN** the best mix of the same run is built twice
- **THEN** both have the same genomes in the same order

### Requirement: Elites and rank order in the best mix
In the best mix, the elites SHALL be the `best` level's elites only, and the rank order of each species SHALL list them first, then the other critters by level from `best` to `dumb`, each level's critters in that level's ranking order. The best mix SHALL use the `best` level's first saved round seed by default.

#### Scenario: Only the best elites are elites
- **WHEN** the best mix of a run is built
- **THEN** its elites are, species by species, the genomes in `best.npz`, and they come first in rank order

### Requirement: Runs that cannot be replayed
Building a replay SHALL fail with an error, before any window opens, when the directory has no `config.json` (not a run), when the generation is not available (the error names it and the available generations), or when a level or the best mix is asked for and the run has no level files (the error says to run `farm levels --run DIR`).

#### Scenario: Not a run directory
- **WHEN** the user runs `farm watch --run some/folder --gen 0` and `some/folder` has no `config.json`
- **THEN** no window opens, the error names `some/folder`, and the program exits with a non-zero status

#### Scenario: Generation not saved
- **WHEN** the user runs `farm watch --run DIR --gen 80` on a run that saved generations 0 to 49
- **THEN** no window opens, the error names generation 80 and the saved range 0 to 49, and the program exits with a non-zero status

#### Scenario: Generation not kept
- **WHEN** the user runs `farm watch --run DIR --gen 10` on a run whose `generations/` folder was deleted and whose levels are generations 0, 18, 25, 40 and 49
- **THEN** no window opens, the error names generation 10 and the available generations 0, 18, 25, 40 and 49, and the program exits with a non-zero status

#### Scenario: Levels not written
- **WHEN** the user runs `farm watch --run DIR --best` on a run that has no `levels/` folder
- **THEN** no window opens, the error says to run `farm levels --run DIR`, and the program exits with a non-zero status
