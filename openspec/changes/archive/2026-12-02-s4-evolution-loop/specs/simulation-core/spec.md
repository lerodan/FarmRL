# Spec Delta

## MODIFIED Requirements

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
