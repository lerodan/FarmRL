# Spec Delta

## Purpose

Defines the headless simulation clock and the rules that keep every simulated round fast, reproducible from a seed, and independent of any rendering library.

## ADDED Requirements

### Requirement: Fixed time step
The simulation SHALL advance in discrete ticks, at 30 ticks per simulated second by default. Simulated time SHALL depend only on the number of ticks, never on wall-clock time.

#### Scenario: One simulated second
- **WHEN** a new world is stepped 30 times with the default configuration
- **THEN** its clock reports tick 30 and 1.0 simulated seconds

#### Scenario: Wall-clock time has no effect
- **WHEN** two worlds with the same seed are stepped the same number of times, one as fast as possible and one with pauses between steps
- **THEN** both reach the same tick with identical state

### Requirement: Seeded determinism
Given the same configuration and the same seed, the simulation SHALL produce identical state at every tick.

#### Scenario: Same seed, same round
- **WHEN** two worlds are created with the same configuration and seed and each is stepped 300 times
- **THEN** their states are identical at every tick

#### Scenario: Different seeds, different rounds
- **WHEN** two worlds are created with the same configuration and different seeds
- **THEN** their initial apple positions differ

### Requirement: Headless operation
The simulation SHALL run without a display and SHALL NOT load the rendering library.

#### Scenario: Simulating without pygame
- **WHEN** a fresh Python process imports the simulation, creates a world and steps it 100 times
- **THEN** the process completes without error and pygame was never imported

### Requirement: Single source of configuration
Every tunable simulation parameter SHALL come from one configuration object, whose defaults match `docs/PRD.md` §4. Invalid values SHALL be rejected when the configuration is created.

#### Scenario: Overriding a parameter
- **WHEN** a world is created with a configuration whose apple cap is 10
- **THEN** the world never holds more than 10 apples

#### Scenario: Rejecting an invalid configuration
- **WHEN** a configuration is created whose world width is not a multiple of the tile size
- **THEN** creation fails with an error that names the invalid parameter
