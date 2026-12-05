# Spec Delta

## MODIFIED Requirements

### Requirement: Fox inputs
Inputs 4–6 SHALL describe the nearest fox and inputs 7–9 the second-nearest fox, by distance between centers, among every fox on the field, including foxes still standing in an opening. A fox that does not exist, or has not arrived yet, SHALL read as an absent target.

#### Scenario: Farm without foxes
- **WHEN** a world configured with zero foxes is sensed
- **THEN** inputs 4 to 9 of every critter are 0

#### Scenario: Two nearest of four foxes
- **WHEN** a critter at (1000, 600) heads toward increasing x, with foxes at (1100, 600), (1000, 400), (1600, 600) and (300, 600)
- **THEN** its inputs 4 to 6 are sin 0, cos 1 and proximity 1 - 100 / D, and its inputs 7 to 9 are sin -1, cos 0 and proximity 1 - 200 / D

#### Scenario: Before the first fox
- **WHEN** a world with the default configuration is sensed at tick 0
- **THEN** inputs 4 to 9 of every critter are 0, as no fox has come in through the gate yet

#### Scenario: Foxes waiting in the openings
- **WHEN** a world with `foxes.entry` set to `corners` is sensed at tick 0
- **THEN** inputs 4 to 9 of every critter describe the two foxes, among the four waiting in the openings, nearest to it, and none of them reads as absent

#### Scenario: A single fox
- **WHEN** a world configured with one fox is sensed at tick 90, when the fox stands in the gate
- **THEN** inputs 4 to 6 of every critter describe that fox, and inputs 7 to 9 are 0

### Requirement: Nearest point on the fence
Inputs 10–12 SHALL describe the point on the edge of the area inside the fence that is nearest to the critter's center. The openings, the gate or the corner openings, SHALL count as fence, since critters cannot leave the area inside it.

#### Scenario: Near the left fence
- **WHEN** a critter at (100, 600) heads toward increasing x
- **THEN** its fence inputs describe the point (50, 600): sin 0, cos -1, and proximity 1 - 50 / D

#### Scenario: Near the top fence
- **WHEN** a critter at (1000, 80) heads toward increasing x
- **THEN** its fence inputs describe the point (1000, 50): sin -1, cos 0, and proximity 1 - 30 / D

#### Scenario: In front of the gate
- **WHEN** a critter at (1075, 1100) heads toward increasing x
- **THEN** its fence inputs describe the point (1075, 1150) on the gate: sin 1, cos 0, and proximity 1 - 50 / D
