# simulation-core Specification

## Purpose

Defines the headless simulation clock and the rules that keep every simulated round fast, reproducible from a seed, and independent of any rendering library.

## Requirements

### Requirement: Fixed time step
The simulation SHALL advance in discrete ticks, at 30 ticks per simulated second by default. Simulated time SHALL depend only on the number of ticks, never on wall-clock time.

#### Scenario: One simulated second
- **WHEN** a new world is stepped 30 times with the default configuration
- **THEN** its clock reports tick 30 and 1.0 simulated seconds

#### Scenario: Wall-clock time has no effect
- **WHEN** two worlds with the same seed are stepped the same number of times, one as fast as possible and one with pauses between steps
- **THEN** both reach the same tick with identical state

### Requirement: Seeded determinism
Given the same configuration, the same seed and the same genomes, the simulation SHALL produce identical state at every tick, including the apples, every fox's position, and every critter's position, heading, energy, apples eaten, and tick and cause of death, and SHALL produce identical round results.

#### Scenario: Same seed, same round
- **WHEN** two worlds are created with the same configuration, seed and genomes (40 per species) and each is stepped 300 times
- **THEN** their states, foxes included, are identical at every tick

#### Scenario: Same seed, same results
- **WHEN** a whole round is played twice headless with the same configuration, seed and genomes
- **THEN** both rounds end at the same tick for the same reason, with identical results for every critter

#### Scenario: Different seeds, different rounds
- **WHEN** two worlds are created with the same configuration and different seeds
- **THEN** their initial apple positions differ

### Requirement: Headless operation
The simulation SHALL run without a display and SHALL NOT load the rendering library.

#### Scenario: Simulating without pygame
- **WHEN** a fresh Python process imports the simulation, creates a world with 120 critters with random brains and steps it 100 times
- **THEN** the process completes without error and pygame was never imported

### Requirement: Single source of configuration
Every tunable parameter of the simulation and of the evolution SHALL come from one configuration object, whose defaults match `docs/PRD.md` §4, §5 and §6. Invalid values SHALL be rejected when the configuration is created. A configuration SHALL convert to JSON and back into an equal configuration.

#### Scenario: Overriding a parameter
- **WHEN** a world is created with a configuration whose apple cap is 10
- **THEN** the world never holds more than 10 apples

#### Scenario: Rejecting an invalid configuration
- **WHEN** a configuration is created whose world width is not a multiple of the tile size
- **THEN** creation fails with an error that names the invalid parameter

#### Scenario: Rejecting an invalid species
- **WHEN** a configuration is created with a species whose speed is 0
- **THEN** creation fails with an error that names the species and the speed parameter

#### Scenario: Saving and loading
- **WHEN** a configuration with 3 foxes, an apple cap of 90 and 2 rounds per generation is converted to JSON and back
- **THEN** the result equals the original configuration

#### Scenario: Loading an invalid value
- **WHEN** a configuration is loaded from JSON whose fox speed is 0
- **THEN** loading fails with an error that names the fox speed parameter
