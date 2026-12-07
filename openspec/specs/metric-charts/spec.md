# metric-charts Specification

## Purpose

Defines `farm plot`: the charts drawn from a run's `metrics.csv` for the slides, showing how each species learned over the generations, and the files they are written to.

## Requirements

### Requirement: Plotting a run
`farm plot --run DIR` SHALL read the run's `metrics.csv` and `config.json` and write three charts, `fitness`, `deaths` and `apples`, each as an SVG file and a PNG file of 1920 × 1080 pixels, to `--out-dir`, by default `presentation/assets/charts/`. It SHALL need no generation or level file, and SHALL stop with an error when the directory is not a run.

#### Scenario: Charts of the reference run
- **WHEN** the user runs `farm plot --run reference`
- **THEN** `presentation/assets/charts/` holds `fitness.svg`, `fitness.png`, `deaths.svg`, `deaths.png`, `apples.svg` and `apples.png`, and the program exits with status 0

#### Scenario: Not a run
- **WHEN** the user runs `farm plot --run docs`
- **THEN** the program prints an error saying that `docs` is not a run, and writes no file

### Requirement: Fitness chart
The `fitness` chart SHALL show one panel per species, side by side, on one shared vertical axis in seconds alive. Each panel SHALL show the best, mean and median fitness of each generation, and a dashed line at the round's tick cap, the most a critter can live.

#### Scenario: Reading the fitness chart
- **WHEN** the `fitness` chart of the reference run is opened
- **THEN** it has a bird, a rabbit and a mouse panel, each with a best, a mean and a median line over generations 0 to 299 in seconds, under a dashed line at 180 s

### Requirement: Deaths chart
The `deaths` chart SHALL show one panel per species. Each panel SHALL stack, for each generation, how many of the species' critters were caught, starved, or were still alive when the round ended, so the stack always reaches the number of critters per species.

#### Scenario: Reading the deaths chart
- **WHEN** the `deaths` chart of the reference run is opened
- **THEN** each species' panel stacks caught, starved and alive at the end, and the stack reaches 40 at every generation

### Requirement: Apples chart
The `apples` chart SHALL show the mean number of apples eaten per critter in each generation, with one line per species on one panel, so the species can be compared.

#### Scenario: Reading the apples chart
- **WHEN** the `apples` chart of the reference run is opened
- **THEN** it shows a bird, a rabbit and a mouse line over generations 0 to 299

### Requirement: Noise and trend
With one round per generation, values jump from one generation to the next. Every line SHALL be drawn twice: the raw value of each generation, thin and faint, and under it the trend, a moving average over 9 generations, solid. The stacked deaths SHALL show the trend only, and the chart SHALL say so.

#### Scenario: A noisy series
- **WHEN** a chart's mean fitness line is looked at
- **THEN** the raw values show as a faint line and the 9-generation average as a solid line in the same color

### Requirement: Milestones on the charts
Every chart SHALL mark the milestone generations with a thin vertical line labeled with the generation, so the charts point to the milestone videos. They SHALL be `--milestones A,B,...`, each a number or `last`, by default 0, 10, 50 and `last`.

#### Scenario: Default milestones
- **WHEN** the charts of the reference run are opened
- **THEN** each panel has thin vertical lines at generations 0, 10, 50 and 299

### Requirement: Chart look
The charts SHALL have a dark background, light text, and one legend per chart naming every series. Series colors SHALL be assigned in a fixed order from a palette checked for color-vision deficiencies on the dark background, and the same series SHALL keep the same color in every panel of a chart. Titles and axes SHALL state what is shown and in which unit.

#### Scenario: Colors that stay put
- **WHEN** the three panels of the `fitness` chart are compared
- **THEN** best, mean and median have the same color in every panel, and the legend names them

### Requirement: Reproducible charts
Plotting the same run twice SHALL write byte-identical files, so that charts committed to the repository only change when the data does.

#### Scenario: Plotting again
- **WHEN** `farm plot --run reference` is run twice into two directories
- **THEN** each file in one directory is byte-identical to the file of the same name in the other
