# Spec Delta

## MODIFIED Requirements

### Requirement: Tick cap
A round that has not ended by the species condition SHALL end at tick 5400 (180 simulated seconds) by default. The cap SHALL be configurable.

#### Scenario: Reaching the cap
- **WHEN** a round runs with critters that cannot die before tick 5400
- **THEN** the round ends at tick 5400, and the reason is the tick cap

### Requirement: Play a whole round headless
The simulation SHALL offer one call that takes a configuration, a seed and genomes for every species, plays the round to its end without a display, and returns the round results.

#### Scenario: A generation-0 round
- **WHEN** a round is played with the default configuration and 40 random generation-0 genomes per species
- **THEN** it ends by itself, at or before tick 5400, and returns one result for each of the 120 critters
