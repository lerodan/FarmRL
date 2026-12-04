# round-lifecycle Specification

## Purpose

Defines one round of the farm from start to end: the fixed order of steps in every tick, when the round ends, and the result it reports for each critter. The round is the unit that the genetic algorithm scores: a critter's fitness is how many ticks it stayed alive in it.

## Requirements

### Requirement: Order within a tick
Each tick SHALL run, in order: sense, think (one batched forward pass), turn and move the critters, push critters apart, move the foxes (after the grace period), push foxes apart, resolve catches, resolve eating, drain energy, resolve starvation, then spawn apples.

#### Scenario: Eating just in time
- **WHEN** a hungry critter with one tick of energy left touches an apple during a tick
- **THEN** it eats before its energy drains, and it is still alive after the tick

#### Scenario: Caught before eating
- **WHEN** a hungry critter touches an apple and is caught by a fox in the same tick
- **THEN** it dies caught, it does not eat, and the apple stays on the field

#### Scenario: Caught before starving
- **WHEN** a critter with one tick of energy left is caught by a fox
- **THEN** it dies caught, not starved

### Requirement: End when few critters are left
A round SHALL end at the first tick at which every species has 2 or fewer critters alive, by default. The threshold SHALL be configurable. The condition SHALL also be checked when the world is created. A world without critters, the empty farm, SHALL have no round to end: it runs until it is closed.

#### Scenario: One species still has three
- **WHEN** 2 birds, 2 rabbits and 3 mice are alive
- **THEN** the round goes on

#### Scenario: Every species down to two
- **WHEN** the third-to-last mouse dies at tick 812 while 2 or fewer birds and rabbits are alive
- **THEN** the round ends at tick 812

#### Scenario: A species dying out does not end the round
- **WHEN** every bird has died while 10 rabbits are alive
- **THEN** the round goes on

#### Scenario: Small populations
- **WHEN** a world is created with 2 critters per species and the default threshold
- **THEN** its round is already over at tick 0

#### Scenario: The empty farm never ends
- **WHEN** a world without genomes is stepped 3000 times
- **THEN** its round is never over

### Requirement: Tick cap
A round that has not ended by the species condition SHALL end at tick 5400 (180 simulated seconds) by default. The cap SHALL be configurable.

#### Scenario: Reaching the cap
- **WHEN** a round runs with critters that cannot die before tick 5400
- **THEN** the round ends at tick 5400, and the reason is the tick cap

### Requirement: No steps after the end
Once a round is over, stepping the world SHALL fail with an error that says the round is over, and the world's state SHALL stay as it was at the end.

#### Scenario: Stepping a finished round
- **WHEN** a world whose round is over is stepped
- **THEN** the step fails with an error, and the tick and every critter's state are unchanged

### Requirement: Round results
When a round ends, it SHALL report its end tick, the reason it ended (few critters left, or the tick cap), and for each critter in genome order: its species, its ticks alive, its apples eaten, and its outcome: starved, caught, or survived. Ticks alive SHALL be the tick of death, or the end tick for a critter that survived.

#### Scenario: Results of a finished round
- **WHEN** a round ends at tick 1400, with a bird caught at tick 350 and a mouse still alive
- **THEN** the bird's result is 350 ticks alive, caught, and the mouse's is 1400 ticks alive, survived

#### Scenario: Results in genome order
- **WHEN** a round with 40 genomes per species ends
- **THEN** it reports 120 results, the first 40 for the birds' genomes in the order they were given, then the rabbits', then the mice'

### Requirement: Play a whole round headless
The simulation SHALL offer one call that takes a configuration, a seed and genomes for every species, plays the round to its end without a display, and returns the round results.

#### Scenario: A generation-0 round
- **WHEN** a round is played with the default configuration and 40 random generation-0 genomes per species
- **THEN** it ends by itself, at or before tick 5400, and returns one result for each of the 120 critters
