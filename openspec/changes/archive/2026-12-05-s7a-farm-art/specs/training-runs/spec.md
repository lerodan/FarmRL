# Spec Delta

## ADDED Requirements

### Requirement: Runs saved with a removed parameter
A saved configuration whose `render` section holds `decoration_density`, a parameter that no longer exists, SHALL load as if the parameter were absent. Any other unknown parameter SHALL still fail to load, with an error that names it.

#### Scenario: A run saved with the decoration density
- **WHEN** a saved configuration whose `render` section holds `decoration_density` 0.15 is loaded
- **THEN** it loads, and equals the same configuration saved without that parameter

#### Scenario: The reference run
- **WHEN** the configuration of `reference/` is loaded from its `config.json`, which holds `render.decoration_density`
- **THEN** it equals the default configuration

#### Scenario: Another unknown parameter
- **WHEN** a saved configuration whose `render` section holds `decoration_size` is loaded
- **THEN** loading fails with an error that names `render.decoration_size`
