# Spec Delta

## MODIFIED Requirements

### Requirement: Reference run can be watched and evaluated
The reference run SHALL be usable as a run directory without its other generation files: `farm watch` and `farm snapshot` with `--run reference` and `--best`, any `--level`, `--gen 0`, `--gen 10`, `--gen 50` or `--gen last`, `farm eval --run reference`, `farm record --run reference --milestones --grid`, `farm plot --run reference` and `farm diagrams --run reference`.

#### Scenario: Watching the reference run
- **WHEN** the user runs `farm watch --run reference --best` on a fresh clone
- **THEN** a window plays the best mix of the reference run

#### Scenario: Evaluating the reference run
- **WHEN** the user runs `farm eval --run reference --out other.csv`
- **THEN** `other.csv` is byte-identical to `reference/eval.csv`

#### Scenario: Media from a fresh clone
- **WHEN** the user runs `farm record --run reference --milestones --grid` and `farm plot --run reference` on a fresh clone with ffmpeg installed
- **THEN** both succeed, and the charts written are byte-identical to those committed in `presentation/assets/charts/`

#### Scenario: Diagrams from a fresh clone
- **WHEN** the user runs `farm diagrams --run reference` on a fresh clone
- **THEN** it succeeds, and the diagrams written are byte-identical to those committed in `presentation/assets/diagrams/`
