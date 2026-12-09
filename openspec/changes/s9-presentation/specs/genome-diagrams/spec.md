# Spec Delta

## Purpose

Defines `farm diagrams`: the diagrams of a run's evolved brains and of the genetic operators, drawn from real genomes for the slides, the diagram of the brain's activation function, and the files they are written to.

## ADDED Requirements

### Requirement: Drawing a run's diagrams
`farm diagrams --run DIR` SHALL read the best genomes of the run's last generation and write five SVG diagrams, `network`, `genome`, `crossover`, `mutation` and `activations`, to `--out-dir`, by default `presentation/assets/diagrams/`. The genomes come from `best.npz`. It SHALL stop with an error when the directory is not a run or has no `best.npz`, and then write no file.

#### Scenario: Diagrams of the reference run
- **WHEN** the user runs `farm diagrams --run reference`
- **THEN** `presentation/assets/diagrams/` holds `network.svg`, `genome.svg`, `crossover.svg`, `mutation.svg` and `activations.svg`, each a valid SVG, and the program exits with status 0

#### Scenario: Not a run
- **WHEN** the user runs `farm diagrams --run docs`
- **THEN** the program prints an error saying that `docs` is not a run, and writes no file

### Requirement: Network diagram
The `network` diagram SHALL draw the brain of the first species' best critter: its inputs, hidden neurons and outputs as columns of nodes, and a line for every weight. Each line SHALL be colored by the weight's sign and drawn stronger for a larger magnitude, in the brain view's colors. Inputs SHALL be labeled by sensor group and row, as in the brain view, and outputs as turn and throttle.

#### Scenario: Reading the network diagram
- **WHEN** the `network` diagram of the reference run is opened
- **THEN** it shows 16 input nodes in six labeled groups, 16 hidden nodes and 2 output nodes, joined by 288 lines, blue for positive weights and red for negative ones

### Requirement: Genome diagram
The `genome` diagram SHALL draw the same critter's genome as one cell per gene, in genome order, colored from red for negative through gray to blue for positive. It SHALL mark the four blocks: input to hidden weights, hidden biases, hidden to output weights and output biases. Each block SHALL be labeled with its gene count, and the whole with the genome size.

#### Scenario: Reading the genome diagram
- **WHEN** the `genome` diagram of the reference run is opened
- **THEN** it shows 306 cells, in blocks labeled 256, 16, 32 and 2

### Requirement: Crossover diagram
The `crossover` diagram SHALL show two parents, the first species' two best genomes, and a child made from them by the training's own uniform crossover with a fixed seed. Each child gene SHALL show which parent it came from. It SHALL show a stretch of genes wide enough to read, and say which genes it shows.

#### Scenario: Reading the crossover diagram
- **WHEN** the `crossover` diagram is opened
- **THEN** each of its child's genes equals the gene at the same place in the parent it is marked as coming from

### Requirement: Mutation diagram
The `mutation` diagram SHALL show the crossover's child before and after the training's own mutation, with its configured rate and noise and a fixed seed. Mutated genes SHALL be marked, and the diagram SHALL state the mutation rate and noise used.

#### Scenario: Reading the mutation diagram
- **WHEN** the `mutation` diagram of the reference run is opened
- **THEN** the genes marked as mutated are the only ones that differ between before and after, and the stated rate and noise are those of the reference run's configuration

### Requirement: Activation functions diagram
The `activations` diagram SHALL draw tanh, the brain's activation function, beside the sigmoid and ReLU, on the same scale. Each SHALL carry its formula, its output's limits and where it is commonly used. Only tanh SHALL be drawn in color.

#### Scenario: Reading the activations diagram
- **WHEN** the `activations` diagram is opened
- **THEN** it shows three curves that equal tanh, the sigmoid and ReLU, with tanh's limits at −1 and +1, the sigmoid's at 0 and 1, and ReLU flat at 0 for negative inputs

### Requirement: Reproducible diagrams
Drawing the same run's diagrams twice SHALL write byte-identical files, so that diagrams committed to the repository only change when the genomes or the code do.

#### Scenario: Drawing again
- **WHEN** `farm diagrams --run reference` is run twice into two directories
- **THEN** each file in one directory is byte-identical to the file of the same name in the other
