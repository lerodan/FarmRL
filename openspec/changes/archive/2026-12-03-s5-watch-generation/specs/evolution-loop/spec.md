# Spec Delta

## MODIFIED Requirements

### Requirement: Training command
`farm train --generations N` SHALL run generations 0 to N−1 without opening a window and print one line per species per generation with: the generation number, the species, the best, mean and median fitness, the mean apples eaten, the deaths by fox and by starvation, and the round length in ticks. `--name` SHALL name the run (default `run`) and `--seed` SHALL set the run seed (default 0). At the end it SHALL print the skill levels (spec `skill-levels`), the rounds played and the time per round.

#### Scenario: Training a few generations
- **WHEN** the user runs `farm train --generations 3 --name demo`
- **THEN** no window opens, the output has 9 stats lines (3 generations × 3 species), then the levels line, then the time per round, and the program exits with status 0

#### Scenario: Invalid generation count
- **WHEN** the user runs `farm train --generations 0`
- **THEN** the program exits with a usage error that names `--generations`
