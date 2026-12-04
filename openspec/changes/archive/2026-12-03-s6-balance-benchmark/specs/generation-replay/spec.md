# Spec Delta

## MODIFIED Requirements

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
