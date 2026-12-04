# Spec Delta

## MODIFIED Requirements

### Requirement: Loading a run
The program SHALL offer one call that opens a run directory and gives its configuration, run seed and name, any saved generation (genomes, fitness, round seeds and round results), and its best genomes. A generation SHALL be available when its generation file exists or, if not, when one of the run's level files holds it, and the run SHALL list its available generations.

#### Scenario: Loading a saved generation
- **WHEN** a run of 2 generations is loaded and its generation 1 is read
- **THEN** the genomes, fitness and round seeds equal those that generation 1 played with and produced

#### Scenario: A generation kept only as a level
- **WHEN** a run of 4 generations has the levels 0, 1, 1, 3 and 3, and its `generations/` folder is deleted
- **THEN** the run lists generations 0, 1 and 3 as available, and reading generation 3 gives the same genomes, fitness, round seeds and round results as before the deletion

#### Scenario: A generation kept nowhere
- **WHEN** the same run is read for generation 2
- **THEN** generation 2 is not available
