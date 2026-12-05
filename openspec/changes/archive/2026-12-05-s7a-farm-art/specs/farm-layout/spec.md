# Spec Delta

## MODIFIED Requirements

### Requirement: Fence around the border
The outermost ring of tiles SHALL be fence, except for the openings where the foxes come in (requirement "Openings for the foxes"). The area inside the fence SHALL be the rectangle from (50, 50) to (2100, 1150) by default, whatever the openings.

#### Scenario: Ring tiles are fence
- **WHEN** the layout is built from the default configuration
- **THEN** every tile in the first and last row and the first and last column is fence, except the three gate tiles in the last row, columns 20 to 22

#### Scenario: Ring tiles with the corner openings
- **WHEN** the layout is built with `foxes.entry` set to `corners`
- **THEN** every tile in the first and last row and the first and last column is fence, except the four corner tiles

#### Scenario: Area inside the fence
- **WHEN** the layout is built from the default configuration, or with `foxes.entry` set to `corners`
- **THEN** the area inside the fence spans x from 50 to 2100 and y from 50 to 1150

## ADDED Requirements

### Requirement: Openings for the foxes
The openings in the fence SHALL depend on `foxes.entry`. With `gate`, the default, the three middle tiles of the bottom row SHALL be one opening, the gate, and the layout SHALL expose its center point. With `corners`, each of the four corner tiles SHALL be an opening, and the layout SHALL expose their center points, in the order top-left, top-right, bottom-left, bottom-right.

#### Scenario: The gate
- **WHEN** the layout is built from the default configuration
- **THEN** the tiles at row 23, columns 20 to 22, are the only openings, spanning x from 1000 to 1150, and the layout exposes one opening center, (1075, 1175)

#### Scenario: Four corner openings
- **WHEN** the layout is built with `foxes.entry` set to `corners`
- **THEN** the tiles at columns 0 and 42 of rows 0 and 23 are openings, and their center points are (25, 25), (2125, 25), (25, 1175) and (2125, 1175)

## REMOVED Requirements

### Requirement: Corner openings
**Reason**: The foxes come in through the gate by default; the corner openings remain only for runs trained with them.
**Migration**: See "Openings for the foxes": with `foxes.entry` set to `corners`, the layout has the same four corner openings, in the same order, as before.
