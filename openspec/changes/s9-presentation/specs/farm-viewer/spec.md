# Spec Delta

## MODIFIED Requirements

### Requirement: Command-line program
The project SHALL install a `farm` command with subcommands. It SHALL offer `watch`, `snapshot`, `train`, `levels`, `eval`, `record`, `plot` and `diagrams`.

#### Scenario: Help lists the subcommands
- **WHEN** the user runs `farm --help`
- **THEN** the output lists the `watch`, `snapshot`, `train`, `levels`, `eval`, `record`, `plot` and `diagrams` subcommands and exits with status 0
