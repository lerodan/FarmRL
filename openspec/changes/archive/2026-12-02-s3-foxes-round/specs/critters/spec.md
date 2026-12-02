# Spec Delta

## MODIFIED Requirements

### Requirement: Per-critter records
The world SHALL record, for every critter: its species, whether it is alive, its energy, its count of apples eaten, and, once it dies, the tick and the cause of its death. The cause SHALL be starvation or being caught by a fox.

#### Scenario: Record of a starved critter
- **WHEN** a bird that ate 2 apples starves at tick 540
- **THEN** its record shows species bird, not alive, 2 apples eaten, died at tick 540 of starvation

#### Scenario: Record of a caught critter
- **WHEN** a mouse that ate 5 apples is caught by a fox at tick 700
- **THEN** its record shows species mouse, not alive, 5 apples eaten, died at tick 700, caught

#### Scenario: Record of a living critter
- **WHEN** a critter is still alive
- **THEN** its record shows it alive, with no tick or cause of death

## REMOVED Requirements

### Requirement: Order within a tick
**Reason**: The order of steps in a tick now includes moving the foxes, pushing them apart and resolving catches, so it belongs to the round as a whole rather than to the critters.
**Migration**: See the "Order within a tick" requirement of the `round-lifecycle` capability, which keeps the "Eating just in time" scenario.
