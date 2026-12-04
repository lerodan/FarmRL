# Spec Delta

## MODIFIED Requirements

### Requirement: Window fits the screen
By default the watch window SHALL show the whole 2150 × 1200 frame scaled by the largest factor, at most 1.0, that fits the usable area of the desktop while keeping the frame's aspect ratio. `--scale S` SHALL override the factor. When the window holds the brain view's side panel (spec `brain-view`), it SHALL be wider by the panel, scaled by the same factor; otherwise its size SHALL not depend on the brain view.

#### Scenario: Large desktop
- **WHEN** the desktop is 5120 × 1440
- **THEN** the window is 2150 × 1200

#### Scenario: Large desktop with the side panel
- **WHEN** the desktop is 5120 × 1440 and the window opens with the brain view on
- **THEN** the window is 2910 × 1200

#### Scenario: Laptop desktop
- **WHEN** the desktop is 1512 × 982
- **THEN** the window keeps the frame's aspect ratio and fits within the desktop with room left for the menu bar and the window title bar

#### Scenario: Explicit scale
- **WHEN** the user runs `farm watch --empty --scale 0.5`
- **THEN** the window is 1075 × 600
