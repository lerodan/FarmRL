# Spec Delta

## ADDED Requirements

### Requirement: Sensed targets
For each living critter, the world SHALL report the point each target sensor reads: the nearest apple, the nearest and second-nearest fox, the nearest point on the fence and the nearest other critter, or no point for an absent target. Encoding these points as in "Egocentric target encoding" SHALL give exactly the critter's inputs 1–15.

#### Scenario: Points of a hand-placed scene
- **WHEN** a critter at (1000, 700) has apples at (1100, 700) and (1000, 300), foxes at (1000, 500), (1600, 700) and (300, 700), and another critter at (1000, 750)
- **THEN** its sensed targets are the apple (1100, 700), the foxes (1000, 500) and (1600, 700), the fence point (1000, 1150) and the critter (1000, 750)

#### Scenario: Absent targets have no point
- **WHEN** a critter is the last one alive and the field holds no apples
- **THEN** its apple and nearest-critter targets have no point

#### Scenario: Targets match the inputs
- **WHEN** a world with the default configuration has played 300 ticks of a round with random brains
- **THEN** for every living critter, encoding its sensed targets gives its inputs 1–15 exactly
