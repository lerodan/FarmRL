# Spec Delta

## MODIFIED Requirements

### Requirement: Seeded determinism
Given the same configuration, the same seed and the same genomes, the simulation SHALL produce identical state at every tick, including the apples and every critter's position, heading, energy, apples eaten, and tick and cause of death.

#### Scenario: Same seed, same round
- **WHEN** two worlds are created with the same configuration, seed and genomes (40 per species) and each is stepped 300 times
- **THEN** their states are identical at every tick

#### Scenario: Different seeds, different rounds
- **WHEN** two worlds are created with the same configuration and different seeds
- **THEN** their initial apple positions differ

### Requirement: Headless operation
The simulation SHALL run without a display and SHALL NOT load the rendering library.

#### Scenario: Simulating without pygame
- **WHEN** a fresh Python process imports the simulation, creates a world with 120 critters with random brains and steps it 100 times
- **THEN** the process completes without error and pygame was never imported

### Requirement: Single source of configuration
Every tunable simulation parameter SHALL come from one configuration object, whose defaults match `docs/PRD.md` §4 and §5. Invalid values SHALL be rejected when the configuration is created.

#### Scenario: Overriding a parameter
- **WHEN** a world is created with a configuration whose apple cap is 10
- **THEN** the world never holds more than 10 apples

#### Scenario: Rejecting an invalid configuration
- **WHEN** a configuration is created whose world width is not a multiple of the tile size
- **THEN** creation fails with an error that names the invalid parameter

#### Scenario: Rejecting an invalid species
- **WHEN** a configuration is created with a species whose speed is 0
- **THEN** creation fails with an error that names the species and the speed parameter
