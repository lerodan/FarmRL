# genetic-algorithm Specification

## Purpose

Defines the genetic algorithm (PRD §6.2): the generation step that turns one species' genomes and their fitness into that species' next generation, by ranking, elitism, a parent pool, uniform crossover and Gaussian mutation. It works on plain arrays of genomes and knows nothing about the farm, so another environment could reuse it.

## Requirements

### Requirement: Genetic algorithm parameters
The genetic algorithm SHALL copy 2 elites, draw parents from the top 8 genomes, and mutate each gene with probability 0.1 by Gaussian noise of standard deviation 0.2, by default. These parameters SHALL be configurable. A parent pool smaller than 2, elites or a parent pool larger than the population, a mutation probability outside 0 to 1, or a negative noise size SHALL be rejected.

#### Scenario: Default parameters
- **WHEN** the default configuration is created
- **THEN** its genetic algorithm parameters are 2 elites, a parent pool of 8, a mutation probability of 0.1 and a noise size of 0.2

#### Scenario: Rejecting a parent pool of one
- **WHEN** a configuration is created with a parent pool of 1
- **THEN** creation fails with an error that names the parent pool parameter

### Requirement: Ranking
The genetic algorithm SHALL rank a species' genomes by fitness, highest first. Genomes with equal fitness SHALL be ranked in a random order drawn from the generator it is given.

#### Scenario: Ranking by fitness
- **WHEN** four genomes with fitness 5, 9, 1 and 7 are ranked
- **THEN** the ranking is the second, the fourth, the first, then the third genome

#### Scenario: Ties broken at random
- **WHEN** 40 genomes with equal fitness are ranked with generators of different seeds
- **THEN** the rankings differ, and ranking again with the same seed gives the same ranking

### Requirement: Elitism
The top genomes of the ranking, 2 by default, SHALL be copied unchanged into the next generation as its first genomes. Elites SHALL never be mutated.

#### Scenario: Elites are copied unchanged
- **WHEN** a next generation is bred with a mutation probability of 1
- **THEN** its first 2 genomes are identical, gene for gene, to the 2 genomes with the highest fitness, in ranking order

### Requirement: Parent pool and pairing
Each child SHALL have two distinct parents, each picked uniformly at random from the top of the ranking, 8 genomes by default. Genomes outside the pool SHALL NOT reproduce.

#### Scenario: Only the pool reproduces
- **WHEN** a next generation is bred without mutation from 40 genomes whose genes all differ
- **THEN** every gene of every child equals the same gene of a genome in the top 8 of the ranking

#### Scenario: Two distinct parents
- **WHEN** 10000 children are paired from a pool of 8
- **THEN** no child has the same genome as both parents, and each pool member is a parent of between 23% and 27% of the children

### Requirement: Uniform crossover
Each gene of a child SHALL come from one of its two parents, chosen independently for each gene, each parent with probability 0.5.

#### Scenario: Genes from two parents only
- **WHEN** a next generation is bred without mutation
- **THEN** every gene of every child equals the same gene of one of its two parents

#### Scenario: Half from each parent
- **WHEN** 38 children of 306 genes are bred without mutation from parents whose genes all differ
- **THEN** between 48% and 52% of all child genes come from the first parent of their child

### Requirement: Gaussian mutation
After crossover, each gene of each child SHALL, independently and with the mutation probability, have noise drawn from a normal distribution of mean 0 and the configured standard deviation added to it.

#### Scenario: Mutation rate holds
- **WHEN** 38 children of 306 genes are bred with a mutation probability of 0.1
- **THEN** between 9% and 11% of the child genes differ from the gene that crossover gave them

#### Scenario: Mutation size
- **WHEN** 38 children of 306 genes are bred with a mutation probability of 1 and a noise size of 0.2
- **THEN** the differences from the crossover genes have a mean within 0.01 of 0 and a standard deviation within 0.01 of 0.2

### Requirement: Same population size
The next generation SHALL have as many genomes as the current one, of the same size and number type: the elites first, then the children.

#### Scenario: Forty in, forty out
- **WHEN** a next generation is bred from 40 genomes of 306 genes
- **THEN** it holds 2 elites followed by 38 children, 40 genomes of 306 32-bit genes

### Requirement: Seeded breeding
Given the same genomes, fitness, parameters and generator seed, the genetic algorithm SHALL produce the same next generation.

#### Scenario: Same seed, same children
- **WHEN** the same generation is bred twice with generators of the same seed
- **THEN** the two next generations are identical

### Requirement: Independent of the farm
The genetic algorithm SHALL depend only on numpy. It SHALL NOT import the farm's simulation, configuration or rendering, nor pygame.

#### Scenario: Breeding without the farm
- **WHEN** a fresh Python process imports the genetic algorithm and breeds a generation of random genomes
- **THEN** the process completes without error, and none of the farm's simulation, configuration or rendering modules, nor pygame, was imported
