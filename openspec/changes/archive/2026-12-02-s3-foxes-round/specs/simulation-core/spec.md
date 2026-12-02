# Spec Delta

## MODIFIED Requirements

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
