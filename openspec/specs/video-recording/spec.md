# video-recording Specification

## Purpose

Defines `farm record`: how a round of the farm becomes an `.mp4` video for the slides, from one generation, from a list of milestone generations, or as a 2 × 2 grid comparing them.

## Requirements

### Requirement: Recording one round
`farm record` SHALL play a round without opening a window and write it to `--out FILE` as a video. It SHALL take `--random`, or `--run DIR` with `--gen N`, `--level NAME` or `--best`, and `--seed` and `--until-all-dead`, as `farm snapshot` does, and play exactly the round that `farm watch` plays with the same options. `--empty` SHALL be a usage error, as no round would end.

#### Scenario: Recording a generation
- **WHEN** the user runs `farm record --run reference --gen last --out best.mp4`
- **THEN** no window opens, `best.mp4` holds the round of generation 299 with its saved round seed, and the program exits with status 0

#### Scenario: Recording random brains
- **WHEN** the user runs `farm record --random --seed 3 --out random.mp4`
- **THEN** `random.mp4` holds the round that `farm watch --random --seed 3` plays

#### Scenario: Nothing would end
- **WHEN** the user runs `farm record --empty --out farm.mp4`
- **THEN** the program prints a usage error and writes no file

### Requirement: Video format
A video SHALL be an H.264 MP4 at 1920 × 1080 and 30 frames per second, with no audio, encoded so that current browsers play it in an HTML `<video>` element and can start before it has fully loaded.

#### Scenario: Format of a recorded video
- **WHEN** a video written by `farm record` is inspected
- **THEN** it is an MP4 holding one H.264 video stream of 1920 × 1080 at 30 frames per second, in the yuv420p pixel format, with no audio stream

### Requirement: One tick per frame
A video SHALL hold one frame per tick, from tick 0 to the tick the round ends, then the last frame again for 3 seconds (90 frames), so it plays in real time and ends on the round's result.

#### Scenario: Length of a video
- **WHEN** a round that ends at tick T is recorded
- **THEN** the video has T + 91 frames, frame k shows tick k for every k up to T, and the last 90 frames show tick T

### Requirement: Video frame layout
Each frame SHALL show the field as the watch window draws it at that tick, scaled to 1920 × 1072 and centered between black bars 4 pixels tall above and below.

#### Scenario: The field in a frame
- **WHEN** frame k of a recorded video is compared with the snapshot of the same round at tick k, scaled to 1920 × 1072
- **THEN** the field in the frame matches the scaled snapshot, apart from the brain view and video compression, and the top and bottom 4 rows are black

### Requirement: Brain view in videos
The video SHALL show the highlighted critter's brain view over the bottom-right corner of the field, drawn at the video's resolution, at 640 × 400 pixels, 12 pixels from the field's right and bottom edges, with the same contents as the brain view in the watch window. `--no-brain` SHALL leave it out.

#### Scenario: Brain view on by default
- **WHEN** the user runs `farm record --run reference --level best --out best.mp4`
- **THEN** every frame shows the brain view of the highlighted critter in the bottom-right corner while that critter's species has critters alive

#### Scenario: Without the brain view
- **WHEN** the user adds `--no-brain`
- **THEN** the bottom-right corner shows the field only

### Requirement: Highlighted species in videos
A video SHALL highlight a critter as the watch window does at the start of a round: the first living critter of the selected species in rank order, with its ring and sensor lines, passing to the next when it dies. `--highlight SPECIES` SHALL select the species, by name; by default it SHALL be the first species. An unknown species name SHALL be a usage error.

#### Scenario: Highlighting the rabbits
- **WHEN** the user runs `farm record --run reference --level best --highlight rabbit --out rabbit.mp4`
- **THEN** the video highlights the rabbits' top elite, and its brain view shows that rabbit

#### Scenario: Unknown species
- **WHEN** the user runs `farm record --run reference --level best --highlight fox --out x.mp4`
- **THEN** the program prints an error that lists the species names and writes no file

### Requirement: Milestone videos
`farm record --run DIR --milestones [A,B,...]` SHALL write one video per listed generation, each a number or `last`, with that generation's saved round seed unless `--seed` is given. Without a list it SHALL record 0, 10, 50 and `last`. The videos SHALL go to `--out-dir`, by default `presentation/assets/videos/`, named `gen_NNNN.mp4` after the generation's number.

#### Scenario: Default milestones of the reference run
- **WHEN** the user runs `farm record --run reference --milestones`
- **THEN** `presentation/assets/videos/` holds `gen_0000.mp4`, `gen_0010.mp4`, `gen_0050.mp4` and `gen_0299.mp4`, each the round its generation was scored on in training

#### Scenario: A milestone that is not available
- **WHEN** the user runs `farm record --run reference --milestones 0,20`
- **THEN** the program stops with an error that names generation 20 before writing any video

### Requirement: Grid video
With `--milestones` and `--grid`, `farm record` SHALL also write `grid.mp4`: the four milestones in a 2 × 2 grid, in list order from the top left, each round in a 960 × 540 cell labeled with its generation. The rounds SHALL play at once from tick 0. A cell whose round has ended SHALL hold its last frame and say so, until the longest round ends; then the whole grid SHALL be held for 3 seconds.

#### Scenario: The grid of the reference run
- **WHEN** the user runs `farm record --run reference --milestones --grid`
- **THEN** `grid.mp4` shows generations 0, 10, 50 and 299 side by side, and lasts as long as the longest of the four rounds plus 3 seconds

#### Scenario: A round ends first
- **WHEN** generation 0's round ends while the others go on
- **THEN** its cell keeps showing its last tick and says that its round is over

#### Scenario: Not four milestones
- **WHEN** the user runs `farm record --run reference --milestones 0,50,last --grid`
- **THEN** the program prints a usage error, as the grid needs four milestones, and writes no file

### Requirement: Grid cells stay readable
Each grid cell SHALL show the field without the HUD, the energy gauges, the highlight or the brain view, which are too small to read at that size, and SHALL keep the elites' stars. Its label SHALL be large enough to read on a slide.

#### Scenario: Contents of a grid cell
- **WHEN** a cell of `grid.mp4` is looked at
- **THEN** it shows the farm, the apples, the critters with their elites' stars, and the foxes, with a generation label and no HUD, gauges, highlight or brain view

### Requirement: ffmpeg is needed
`farm record` SHALL encode with ffmpeg. If ffmpeg is not on the PATH, it SHALL stop with an error that says so before playing any round. If ffmpeg fails, it SHALL stop with an error that includes ffmpeg's message. A video that was not finished, including after Ctrl+C, SHALL not be left behind.

#### Scenario: No ffmpeg
- **WHEN** the user runs `farm record` on a machine without ffmpeg on the PATH
- **THEN** the program prints an error saying that `farm record` needs ffmpeg, exits with a non-zero status, and writes no file

#### Scenario: Interrupted recording
- **WHEN** the user presses Ctrl+C while a video is being written
- **THEN** no partial file is left at the output path

### Requirement: Same frames every time
Recording the same round twice with the same options SHALL render the same frames, so a deleted video can be rebuilt by running the same command again.

#### Scenario: Rebuilding a video
- **WHEN** the same `farm record` command is run twice
- **THEN** both videos decode to the same sequence of frames, up to compression differences
