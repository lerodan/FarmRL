# farm-layout Specification

## Purpose

Defines the geometry of the farm that both the simulation and the renderer rely on: the world size, the tile grid, the fence with its corner openings, the area inside the fence, and the central courtyard.

## Requirements

### Requirement: World and tile grid
The world SHALL measure 2150 × 1200 units and SHALL be divided into a grid of square tiles of 50 units, 43 columns by 24 rows, by default.

#### Scenario: Default grid
- **WHEN** the layout is built from the default configuration
- **THEN** it has 43 columns and 24 rows of 50-unit tiles covering 2150 × 1200 units

### Requirement: Fence around the border
The outermost ring of tiles SHALL be fence, except for the four corner openings. The area inside the fence SHALL be the rectangle from (50, 50) to (2100, 1150) by default.

#### Scenario: Ring tiles are fence
- **WHEN** the layout is built from the default configuration
- **THEN** every tile in the first and last row and the first and last column is fence, except the four corner tiles

#### Scenario: Area inside the fence
- **WHEN** the layout is built from the default configuration
- **THEN** the area inside the fence spans x from 50 to 2100 and y from 50 to 1150

### Requirement: Corner openings
Each of the four corner tiles of the ring SHALL be an opening in the fence, and the layout SHALL expose the center point of each opening.

#### Scenario: Four openings
- **WHEN** the layout is built from the default configuration
- **THEN** the tiles at columns 0 and 42 of rows 0 and 23 are openings, and their center points are (25, 25), (2125, 25), (25, 1175) and (2125, 1175)

### Requirement: Central courtyard
A courtyard of 11 × 8 tiles SHALL sit at the center of the world by default, inside the fence.

#### Scenario: Courtyard position
- **WHEN** the layout is built from the default configuration
- **THEN** the courtyard spans x from 800 to 1350 and y from 400 to 800

#### Scenario: Courtyard that does not fit
- **WHEN** a configuration asks for a courtyard larger than the area inside the fence
- **THEN** creating the configuration fails with an error that names the courtyard size
