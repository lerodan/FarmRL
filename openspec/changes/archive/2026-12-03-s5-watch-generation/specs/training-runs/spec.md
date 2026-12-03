# Spec Delta

## MODIFIED Requirements

### Requirement: Run directory
`farm train` SHALL create a new directory `runs/<timestamp>_<name>/`, with the local start time as `YYYYMMDD-HHMMSS`, holding `config.json`, `metrics.csv`, `generations/`, `best.npz` and `levels/` (spec `skill-levels`), and print its path when it starts. `--runs-dir` SHALL replace `runs/` as the parent directory. If the directory already exists, the program SHALL stop with an error and change nothing.

#### Scenario: A new run
- **WHEN** the user runs `farm train --generations 2 --name demo` at 14:30:05 on 2 December 2026
- **THEN** the directory `runs/20261202-143005_demo/` holds `config.json`, `metrics.csv`, `generations/gen_0000.npz`, `generations/gen_0001.npz`, `best.npz` and the five level files in `levels/`

#### Scenario: Run directory already exists
- **WHEN** a run is started whose directory already exists
- **THEN** the program exits with a non-zero status and an error that names the directory, and the existing files are unchanged
