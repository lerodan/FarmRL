# Spec Delta

## Purpose

Defines the presentation in `presentation/`: the deck that tells the story of the POC in a talk of about 11 minutes for software engineers, using the reference run's videos, charts, diagrams, code and numbers.

## ADDED Requirements

### Requirement: The deck
`presentation/index.html` SHALL be a deck of 14 slides in English, each with a title and a speaker note, in the order of the outline of PRD §9, condensed for a talk of about 11 minutes.

#### Scenario: Opening the deck
- **WHEN** the user opens `presentation/index.html` in a browser
- **THEN** the first slide shows, and the deck has 14 slides, each with a speaker note, in this order: teaser; RL and fitness; the farm and its species; senses and fitness; how a neural network works; activation functions; the brain; the genome; the generation loop; crossover and mutation; evolution in video; fitness chart; what each species learned; limits and next steps

### Requirement: Navigation bar
Under the slides, the deck SHALL show a bar with a Previous button, a slide picker and a Next button. The picker SHALL show the current slide as "N / 14" and list every slide by number and title, and choosing one SHALL go to that slide. The buttons and the picker SHALL follow every move, including those made with the keyboard. Previous SHALL be disabled on the first slide, and Next on the last.

#### Scenario: Going to a slide by number
- **WHEN** the user is on slide 2 and picks "11 · Evolution in video" in the picker
- **THEN** slide 11 shows and the picker reads "11 / 14"

#### Scenario: Buttons and keyboard agree
- **WHEN** the user presses Next, then the right arrow key, from slide 1
- **THEN** slide 3 shows and the picker reads "3 / 14"

#### Scenario: Ends of the deck
- **WHEN** the deck shows slide 1
- **THEN** Previous is disabled and Next is enabled

### Requirement: Presenting
The arrow keys, space and Page Up and Page Down SHALL move between slides. A key SHALL open a speaker view in a second window with the current slide's note, the next slide and a timer. The address SHALL name the current slide, so reloading the page or opening a link stays on it.

#### Scenario: Speaker view
- **WHEN** the user presses S during the talk
- **THEN** a second window shows the current slide's speaker note, the next slide and the elapsed time, and follows the deck as it moves

#### Scenario: Reloading
- **WHEN** the user reloads the page on slide 7
- **THEN** the deck opens on slide 7

### Requirement: Works offline
The deck SHALL load every script, style, font, image and video from files inside `presentation/`, and SHALL work when opened from the file system, with no web server and no network.

#### Scenario: No network
- **WHEN** the user opens `presentation/index.html` from a fresh clone, after `farm record`, on a computer without network access
- **THEN** every slide shows with its text, code, diagrams, charts and videos, and the browser requests nothing from the network

### Requirement: Videos on the slides
Slide 1 SHALL play the milestone video of the last generation, and slide 11 the 2 × 2 grid of generations 0, 10, 50 and the last, both recorded by `farm record --run reference --milestones --grid`. A video SHALL start from the beginning, without sound, when its slide opens, and SHALL stop when its slide closes.

#### Scenario: The grid on slide 11
- **WHEN** the presenter moves to slide 11
- **THEN** the grid video plays from its start, and it stops when the presenter moves on

### Requirement: Missing videos
When a slide's video file does not exist, the slide SHALL show, in place of the player, which file is missing and the command that records it. The rest of the deck SHALL work as usual.

#### Scenario: A fresh clone before recording
- **WHEN** the deck is opened from a fresh clone before `farm record` has been run
- **THEN** slides 1 and 11 each name their missing video and show `uv run farm record --run reference --milestones --grid`, and every other slide shows as usual

### Requirement: Diagrams and charts on the slides
The slides SHALL show the reference run's diagrams from `farm diagrams`: the activation functions on slide 6, the network on slide 7, the genome on slide 8, and the crossover and mutation on slide 10. Slide 3 SHALL show a frame of the reference run's farm from `farm snapshot`, and slide 12 the fitness chart from `farm plot`. The RL loop on slide 2, the single neuron on slide 5 and the generation loop on slide 9 SHALL be drawn on their slides.

#### Scenario: The brain slide
- **WHEN** the presenter shows slide 7
- **THEN** it shows the network diagram of the reference run's best bird beside the forward-pass equations and code

#### Scenario: The farm frame stays current
- **WHEN** the farm's art or simulation changes and `presentation/assets/farm.png` is not made again
- **THEN** the deck's checks fail, because the committed frame differs from a fresh `farm snapshot --run reference --best --ticks 600`

### Requirement: Code from the repository
The code slides SHALL show the batched forward pass (slide 7) and the generation step (slide 9). Each snippet SHALL be the source code as it is in the repository: its lines SHALL appear in the same order, one after another, in a named source file.

#### Scenario: Code that drifted
- **WHEN** a line shown on a code slide is changed in its source file and the deck is not updated
- **THEN** the deck's checks fail and name the snippet and its source file

### Requirement: Numbers match the reference run
Every number in the slide text and speaker notes SHALL be marked with the fact it states, and each fact SHALL equal its value in the reference run or its configuration. Examples are the genome size, the generations, critters per species, each species' speed and energy, the GA parameters and each species' improvement factor. Numbers inside code snippets and images are exempt.

#### Scenario: Improvement factors
- **WHEN** the deck's checks run
- **THEN** slide 13's improvement factors for the bird, the rabbit and the mouse equal those computed from `reference/eval.csv`, written as ×3.90, ×3.40 and ×3.57

#### Scenario: An unmarked number
- **WHEN** a number is added to a slide or a speaker note without a fact mark
- **THEN** the deck's checks fail and quote the text around the number

### Requirement: Look
The deck SHALL use a dark background with light text, in the palette of the charts and the brain view, so slides, charts, diagrams and videos look like one piece. Slides SHALL be 16:9 and scale to fit the browser window above the navigation bar.

#### Scenario: A wide or narrow window
- **WHEN** the browser window is resized during the talk
- **THEN** the slide scales to fit above the bar, keeping its 16:9 shape, and the bar stays visible under it
