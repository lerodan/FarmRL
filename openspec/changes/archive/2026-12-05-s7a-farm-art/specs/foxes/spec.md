# Spec Delta

## ADDED Requirements

### Requirement: Fox entry
`foxes.entry` SHALL say where the foxes come in: `gate`, the default, or `corners`. `foxes.entry_gap_s` SHALL set the seconds between the first foxes coming in through the gate, 1 by default, and SHALL be positive. A saved configuration whose `foxes` section has no `entry` was trained before the gate, and SHALL load with `corners`.

#### Scenario: Default entry
- **WHEN** the default configuration is created
- **THEN** its foxes come in through the gate, 1 s apart

#### Scenario: Unknown entry
- **WHEN** a configuration is created with `foxes.entry` set to `roof`
- **THEN** creation fails with an error that names `foxes.entry` and the two accepted values

#### Scenario: No gap between foxes
- **WHEN** a configuration is created with `foxes.entry_gap_s` set to 0
- **THEN** creation fails with an error that names `foxes.entry_gap_s`

#### Scenario: A run saved before the gate
- **WHEN** a saved configuration whose `foxes` section has no `entry` is loaded
- **THEN** its foxes come in through the corners, so the run's rounds play as they were trained

### Requirement: Coming in through the gate
With `foxes.entry` set to `gate`, no fox SHALL be on the field at tick 0. The first foxes SHALL arrive one at a time: fox i, counted from 0, at the end of tick G + i × E, where G is the last tick of the grace period and E the entry gap in ticks, so at ticks 90, 120, 150 and 180 by default. Each SHALL stand at the gate's center at the end of the tick it arrives. Until it arrives, a fox SHALL not be on the field.

#### Scenario: No fox during the grace period
- **WHEN** a world with the default configuration and 120 critters is stepped to tick 89
- **THEN** it has no fox on the field, and no critter has been caught

#### Scenario: The first fox
- **WHEN** the same world is stepped to tick 90
- **THEN** it has one fox, standing at the gate's center (1075, 1175)

#### Scenario: One at a time
- **WHEN** the same world is stepped to tick 179, then once more
- **THEN** it has 3 foxes at tick 179 and 4 at tick 180, which arrived at ticks 90, 120, 150 and 180

## MODIFIED Requirements

### Requirement: Waiting in the corner openings
With `foxes.entry` set to `corners`, at tick 0 each fox SHALL stand at the center of a corner opening, in this order: top-left (25, 25), top-right (2125, 25), bottom-left (25, 1175), bottom-right (2125, 1175), starting over at top-left for a fifth fox. During the grace period, ticks 1 to 90 by default, foxes SHALL neither move nor catch, whatever the entry.

#### Scenario: Foxes at the openings
- **WHEN** a world is created with the default configuration and `foxes.entry` set to `corners`
- **THEN** its 4 foxes stand at (25, 25), (2125, 25), (25, 1175) and (2125, 1175)

#### Scenario: Grace period
- **WHEN** a world with `foxes.entry` set to `corners` and 120 critters is stepped 90 times
- **THEN** every fox is still at its opening and no critter has been caught

#### Scenario: End of the grace period
- **WHEN** the same world is stepped once more, to tick 91
- **THEN** every fox has moved 4.5 units toward the inside of the farm

### Requirement: Entering through the gap
From the tick after it arrives, and never during the grace period, a fox SHALL first walk in a straight line from its opening to its entry point, the point nearest to its opening in the area where a fox's center may be inside the fence: (1075, 1130) for the gate, or (70, 70), (2080, 70), (70, 1130) and (2080, 1130) for the corner openings, by default. Once there, it SHALL start chasing on the next tick.

#### Scenario: Walking in through the gate
- **WHEN** a world with the default configuration and 120 critters in the courtyard is stepped to tick 91, then to tick 100
- **THEN** the first fox has moved 4.5 units from (1075, 1175) toward (1075, 1130) at tick 91, and stands at (1075, 1130) at tick 100, having walked 45 units in 10 ticks

#### Scenario: Walking in
- **WHEN** a world with `foxes.entry` set to `corners` and 120 critters in the courtyard is stepped to tick 105
- **THEN** the top-left fox stands at (70, 70), having walked 63.6 units in 15 ticks

### Requirement: Turn limit
`foxes.max_turn` SHALL optionally limit how fast a chasing fox turns. With a limit, each fox SHALL keep a heading, starting along its walk in from its opening; each tick a chasing fox SHALL turn its heading toward its nearest living critter by at most the limit, then move by its speed along the new heading. A target exactly behind SHALL turn it toward negative angles. Without a limit, a fox SHALL chase as in "Chasing the nearest critter".

#### Scenario: Turning toward a critter behind
- **WHEN** a fox at (1000, 600) with heading 0, speed 4.5 and a limit of 0.1 rad chases a critter at (900, 650)
- **THEN** after one tick its heading is 0.1 and it stands at (1000 + 4.5 cos 0.1, 600 + 4.5 sin 0.1)

#### Scenario: A target within the limit
- **WHEN** the same fox chases a critter at (1100, 605)
- **THEN** after one tick its heading points straight at (1100, 605) and it has moved 4.5 units that way

#### Scenario: Heading at the start
- **WHEN** a world with a turn limit and `foxes.entry` set to `corners` is created
- **THEN** the top-left fox faces π/4, the direction from its opening (25, 25) to its entry point (70, 70)

#### Scenario: Heading through the gate
- **WHEN** a world with a turn limit and the default entry is stepped to tick 90
- **THEN** the first fox faces -π/2, straight up, the direction from the gate's center (1075, 1175) to its entry point (1075, 1130)

#### Scenario: Turning in a whole round
- **WHEN** a default world with 4 foxes of speed 4.5 and a limit of 0.05 rad plays ticks 200 to 300
- **THEN** no chasing fox turns by more than 0.05 rad in a tick, and a chasing fox away from the fence and the other foxes moves 4.5 units along its heading

#### Scenario: No limit by default
- **WHEN** the default configuration is created
- **THEN** it has no turn limit, and foxes chase exactly as without one

### Requirement: New foxes
A new fox SHALL arrive every `foxes.new_fox_every_s` seconds (20 by default), counted from the end of the grace period, for as long as the round goes on. It SHALL come in through the gate or, with `foxes.entry` set to `corners`, take the next corner opening in the order of "Waiting in the corner openings". It SHALL stand in its opening at the end of the tick it arrives, then walk in and chase like the first foxes. Until it arrives, it SHALL not be on the field.

#### Scenario: The first new fox
- **WHEN** a world with the default configuration and 120 critters is stepped to tick 689, then once more
- **THEN** it has 4 foxes at tick 689 and 5 at tick 690, the fifth standing at the gate's center (1075, 1175), not yet inside

#### Scenario: Walking in
- **WHEN** the same world is stepped to tick 691
- **THEN** the fifth fox has moved 4.5 units from (1075, 1175) toward its entry point (1075, 1130)

#### Scenario: Every new fox through the gate
- **WHEN** foxes with the default configuration hunt until tick 3090
- **THEN** new foxes have arrived at ticks 690, 1290, 1890, 2490 and 3090, each at the gate

#### Scenario: Openings in turn
- **WHEN** foxes with `foxes.entry` set to `corners` hunt until tick 3090
- **THEN** new foxes have arrived at ticks 690, 1290, 1890, 2490 and 3090, with entry points at the top-left, top-right, bottom-left, bottom-right and again top-left
