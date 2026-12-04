# Spec Delta

## MODIFIED Requirements

### Requirement: Periodic spawn
While the field holds fewer apples than the cap, one new apple SHALL appear every tick by default. The interval SHALL be configurable: with an interval of N ticks, apples appear on ticks N, 2N, 3N and so on.

#### Scenario: Spawn schedule
- **WHEN** a world with the default configuration is stepped 60 times
- **THEN** it holds 130 apples

#### Scenario: Between spawn ticks
- **WHEN** a world with a spawn interval of 4 ticks is stepped 3 times, then once more
- **THEN** it still holds 70 apples after the third step, and 71 after the fourth

### Requirement: Apple cap
The field SHALL never hold more than 200 apples by default. A spawn that falls due while the field is full SHALL be skipped, not saved for later.

#### Scenario: Reaching the cap
- **WHEN** a world with the default configuration is stepped 300 times
- **THEN** it holds exactly 200 apples

#### Scenario: Skipped spawns are not queued
- **WHEN** the field has been full for several spawn intervals and then one apple is removed
- **THEN** exactly one apple appears at the next spawn tick, and the field is full again

### Requirement: Removing apples
The simulation SHALL allow apples to be removed from the field, so that later slices can let critters eat them. A removed apple SHALL free room under the cap.

#### Scenario: Removal frees room
- **WHEN** 3 apples are removed from a full field
- **THEN** the field holds 197 apples until the next spawn tick
