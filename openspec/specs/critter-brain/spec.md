# critter-brain Specification

## Purpose

Defines the neural network that controls every critter: its fixed architecture, how a genome of genes maps to its weights, how generation-0 genomes are drawn, and how all brains are evaluated together. The brain knows nothing about the farm, so another game could reuse it.

## Requirements

### Requirement: Fixed architecture
A brain SHALL be a fully connected network with one hidden layer: inputs, then hidden neurons with tanh activation, then outputs with tanh activation. The topology SHALL never change during a run. A critter's brain SHALL have 16 inputs, 16 hidden neurons by default (configurable), and 2 outputs, the same for every species.

#### Scenario: Default genome size
- **WHEN** a critter brain is built with the default configuration
- **THEN** its genome has 306 genes: 256 input-to-hidden weights, 16 hidden biases, 32 hidden-to-output weights and 2 output biases

#### Scenario: Smaller hidden layer
- **WHEN** a critter brain is built with 8 hidden neurons
- **THEN** its genome has 154 genes

### Requirement: Genome layout
A genome SHALL be a flat vector of 32-bit floating-point genes, in this order: the input-to-hidden weights grouped by input (all weights leaving input 1, then input 2, and so on), the hidden biases, the hidden-to-output weights grouped by hidden neuron, then the output biases.

#### Scenario: First gene
- **WHEN** a brain is built from a genome whose first gene is 1 and every other gene is 0
- **THEN** its weight from input 1 to hidden neuron 1 is 1 and every other weight and bias is 0

#### Scenario: First output bias
- **WHEN** a default critter brain is built from a genome whose gene at position 304 (counting from 0) is 1 and every other gene is 0
- **THEN** the bias of output 1 is 1 and every other weight and bias is 0

### Requirement: Genome round trip
Turning a genome into weights and the weights back into a genome SHALL give the original genome, gene for gene.

#### Scenario: Round trip
- **WHEN** 120 random genomes are turned into weights and back into genomes
- **THEN** the result equals the original genomes exactly

### Requirement: Forward pass
A brain SHALL compute `hidden = tanh(inputs · W1 + b1)` and `outputs = tanh(hidden · W2 + b2)`, so every output lies between -1 and 1.

#### Scenario: All-zero genome
- **WHEN** a brain whose genes are all 0 receives any inputs
- **THEN** both outputs are 0

#### Scenario: Output biases only
- **WHEN** a brain whose only non-zero genes are output biases 0.5 and -0.5 receives any inputs
- **THEN** its outputs are tanh(0.5) and tanh(-0.5)

#### Scenario: One path through the network
- **WHEN** a brain whose only non-zero genes are the weight from input 1 to hidden neuron 1 (value 2) and the weight from hidden neuron 1 to output 1 (value 3) receives inputs whose first value is 0.5
- **THEN** output 1 is tanh(3 · tanh(1)) and output 2 is 0

### Requirement: Batched evaluation
All brains in a world SHALL be evaluated in one batched call, whatever their species, each with its own genome. The result for each brain SHALL equal the result of evaluating that brain on its own.

#### Scenario: Batch shapes
- **WHEN** 120 brains receive a batch of 120 input vectors of 16 values
- **THEN** the call returns 120 output vectors of 2 values

#### Scenario: Batch equals one at a time
- **WHEN** 120 brains with different genomes are evaluated together, and then each is evaluated alone on the same inputs
- **THEN** the outputs are the same

### Requirement: Generation-0 initialization
Generation-0 genomes SHALL have every gene, weights and biases alike, drawn independently from a normal distribution with mean 0 and standard deviation 0.5 by default. Drawing SHALL be reproducible from a seed.

#### Scenario: Distribution of genes
- **WHEN** 120 default genomes are drawn
- **THEN** the mean of their 36,720 genes is within 0.02 of 0 and their standard deviation is within 0.02 of 0.5

#### Scenario: Same seed, same genomes
- **WHEN** genomes are drawn twice with the same seed, and once with a different seed
- **THEN** the first two draws are identical and the third differs

### Requirement: Independence from the farm
The brain SHALL be usable without loading the farm simulation, the farm configuration or the rendering library.

#### Scenario: Brain alone
- **WHEN** a fresh Python process imports the brain, draws genomes and evaluates a batch
- **THEN** the process completes without error and never loaded the farm simulation, the farm configuration or pygame

### Requirement: Hidden activations
A brain SHALL be able to return, along with its outputs, the activations of its hidden neurons, `tanh(inputs · W1 + b1)`, for any number of brains at once. The outputs returned with them SHALL equal those of the forward pass.

#### Scenario: Hidden layer of one brain
- **WHEN** a brain with 16 inputs, 16 hidden neurons and 2 outputs is given an input vector
- **THEN** it returns 16 hidden activations equal to `tanh(inputs · W1 + b1)` and 2 outputs equal to its forward pass on the same inputs

#### Scenario: Many brains at once
- **WHEN** 120 brains are given 120 input vectors in one call
- **THEN** row k of the hidden activations and of the outputs equals what brain k returns on its own
