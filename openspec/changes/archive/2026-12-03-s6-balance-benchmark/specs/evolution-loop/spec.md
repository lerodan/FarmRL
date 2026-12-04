# Spec Delta

## ADDED Requirements

### Requirement: Training with other parameters
`farm train` SHALL accept `--set PARAM=VALUE`, any number of times, to train with the default configuration changed in those parameters. PARAM SHALL name a parameter by its section and name, such as `foxes.speed`, or a species parameter by the species name, such as `critters.species.mouse.max_energy_s`. VALUE SHALL be read as the parameter's type. The run's `config.json` SHALL record the values used.

#### Scenario: Overriding two parameters
- **WHEN** the user runs `farm train --generations 1 --set foxes.count=3 --set critters.species.mouse.max_energy_s=20`
- **THEN** the run's `config.json` has 3 foxes and a mouse reserve of 20 s, every other parameter has its default value, and the round is played with 3 foxes

#### Scenario: The same parameter twice
- **WHEN** the user runs `farm train --generations 1 --set foxes.count=3 --set foxes.count=2`
- **THEN** the run trains with 2 foxes

### Requirement: Invalid overrides
A `--set` without `=`, an unknown parameter, a value that is not of the parameter's type, or a value the configuration rejects SHALL be a usage error that names the parameter, and no run directory SHALL be created.

#### Scenario: Unknown parameter
- **WHEN** the user runs `farm train --generations 1 --set foxes.colour=red`
- **THEN** the program prints a usage error that names `foxes.colour`, exits with a non-zero status, and creates no run directory

#### Scenario: Value of the wrong type
- **WHEN** the user runs `farm train --generations 1 --set foxes.count=2.5`
- **THEN** the program prints a usage error that names `foxes.count` and exits with a non-zero status

#### Scenario: Value the configuration rejects
- **WHEN** the user runs `farm train --generations 1 --set foxes.count=-1`
- **THEN** the program prints a usage error that names `foxes.count` and exits with a non-zero status

#### Scenario: Unknown species
- **WHEN** the user runs `farm train --generations 1 --set critters.species.cat.speed=5`
- **THEN** the program prints a usage error that names `critters.species.cat` and exits with a non-zero status
