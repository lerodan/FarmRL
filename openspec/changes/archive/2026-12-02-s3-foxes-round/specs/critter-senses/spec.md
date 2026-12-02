# Spec Delta

## MODIFIED Requirements

### Requirement: Fox inputs
Inputs 4–6 SHALL describe the nearest fox and inputs 7–9 the second-nearest fox, by distance between centers, among every fox in the world, including foxes still waiting in the corner openings. A fox that does not exist SHALL read as an absent target.

#### Scenario: Farm without foxes
- **WHEN** a world configured with zero foxes is sensed
- **THEN** inputs 4 to 9 of every critter are 0

#### Scenario: Two nearest of four foxes
- **WHEN** a critter at (1000, 600) heads toward increasing x, with foxes at (1100, 600), (1000, 400), (1600, 600) and (300, 600)
- **THEN** its inputs 4 to 6 are sin 0, cos 1 and proximity 1 - 100 / D, and its inputs 7 to 9 are sin -1, cos 0 and proximity 1 - 200 / D

#### Scenario: Foxes waiting in the openings
- **WHEN** a world with the default configuration is sensed at tick 0
- **THEN** inputs 4 to 9 of every critter describe the two foxes, among the four waiting in the openings, nearest to it, and none of them reads as absent

#### Scenario: A single fox
- **WHEN** a world configured with one fox is sensed
- **THEN** inputs 4 to 6 of every critter describe that fox, and inputs 7 to 9 are 0
