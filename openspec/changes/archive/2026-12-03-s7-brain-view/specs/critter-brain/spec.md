# Spec Delta

## ADDED Requirements

### Requirement: Hidden activations
A brain SHALL be able to return, along with its outputs, the activations of its hidden neurons, `tanh(inputs · W1 + b1)`, for any number of brains at once. The outputs returned with them SHALL equal those of the forward pass.

#### Scenario: Hidden layer of one brain
- **WHEN** a brain with 16 inputs, 16 hidden neurons and 2 outputs is given an input vector
- **THEN** it returns 16 hidden activations equal to `tanh(inputs · W1 + b1)` and 2 outputs equal to its forward pass on the same inputs

#### Scenario: Many brains at once
- **WHEN** 120 brains are given 120 input vectors in one call
- **THEN** row k of the hidden activations and of the outputs equals what brain k returns on its own
