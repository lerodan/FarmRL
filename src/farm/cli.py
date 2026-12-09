"""Command-line entry point: `farm <command>`."""

import argparse
import sys
from pathlib import Path

from farm.config import ConfigError, FarmConfig, with_overrides
from farm.runs import LEVELS

DEFAULT_MILESTONES = "0,10,50,last"
"""The milestone generations of the videos and the charts."""
VIDEOS_DIR = Path("presentation/assets/videos")
CHARTS_DIR = Path("presentation/assets/charts")
DIAGRAMS_DIR = Path("presentation/assets/diagrams")

WATCH_KEYS = (
    "keys: space pauses and resumes; + and - change the speed (x0.25 to x8); r restarts the "
    "round; h highlights the next species, then nobody; b shows or hides the highlighted "
    "critter's brain view; g shows or hides the energy gauges; Esc quits"
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="farm", description="Farm neuroevolution POC.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    watch = commands.add_parser("watch", help="open a window and watch the farm")
    _add_mode(watch)
    _add_seed(watch)
    _add_until_all_dead(watch)
    _add_brain(
        watch,
        "start with the highlighted critter's brain view on: in a side panel to the right of "
        "the field when the screen has room for it, else over the field's bottom-right corner",
    )
    watch.add_argument(
        "--scale",
        type=_positive_float,
        default=None,
        help="window scale factor (default: fit the screen, at most 1.0)",
    )
    watch.epilog = WATCH_KEYS

    snapshot = commands.add_parser(
        "snapshot", help="write one rendered frame to a PNG file, without opening a window"
    )
    _add_mode(snapshot)
    _add_seed(snapshot)
    _add_until_all_dead(snapshot)
    _add_brain(snapshot, "draw the highlighted critter's brain view over the bottom-right corner")
    snapshot.add_argument(
        "--ticks",
        type=_non_negative_int,
        default=0,
        help="ticks to run before the snapshot; with --random it stops early if the round ends",
    )
    snapshot.add_argument("--out", type=Path, required=True, help="PNG file to write")

    record = commands.add_parser(
        "record",
        help="record a round to an .mp4 video for the slides, without opening a window "
        "(needs ffmpeg)",
    )
    which = _add_mode(record)
    which.add_argument(
        "--milestones",
        nargs="?",
        const=DEFAULT_MILESTONES,
        type=_generation_list,
        metavar="A,B,...",
        help="with --run: record one video per generation, each a number or 'last', into "
        f"--out-dir as gen_NNNN.mp4 (without a list: {DEFAULT_MILESTONES})",
    )
    _add_seed(record)
    _add_until_all_dead(record)
    record.add_argument(
        "--highlight",
        metavar="SPECIES",
        default=None,
        help="the species whose critter is highlighted, with its brain view (default: the "
        "first species)",
    )
    record.add_argument(
        "--no-brain", action="store_true", help="leave out the highlighted critter's brain view"
    )
    record.add_argument("--out", type=Path, default=None, help="the .mp4 file of one video")
    record.add_argument(
        "--grid",
        action="store_true",
        help="with four --milestones: also record grid.mp4, the four rounds side by side",
    )
    record.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help=f"with --milestones: where the videos go (default: {VIDEOS_DIR})",
    )
    record.epilog = (
        "1920 x 1080 H.264 at 30 fps, one tick per frame, the last frame held for 3 s; the "
        "brain view is on by default"
    )

    train = commands.add_parser(
        "train", help="evolve the critters headless and save every generation in a run directory"
    )
    train.add_argument(
        "--generations", type=_positive_int, required=True, help="generations to run"
    )
    train.add_argument(
        "--name", type=_run_name, default="run", help="run name, part of the directory name"
    )
    train.add_argument("--seed", type=int, default=0, help="run seed (default: 0)")
    train.add_argument(
        "--set",
        dest="overrides",
        action="append",
        type=_override,
        default=[],
        metavar="PARAM=VALUE",
        help="change one configuration parameter for this run, such as foxes.speed=4.0 or "
        "critters.species.mouse.max_energy_s=20; repeat it for more (the last one wins)",
    )
    train.add_argument(
        "--runs-dir",
        type=Path,
        default=Path("runs"),
        help="where run directories are created (default: runs)",
    )
    train.epilog = "Ctrl+C stops the run; every finished generation stays saved"

    levels = commands.add_parser(
        "levels",
        help="choose a run's five skill levels (dumb, medium, ok, good, best) and save them",
    )
    levels.add_argument("--run", type=Path, required=True, help="run directory")
    levels.add_argument(
        "--gens",
        type=_level_generations,
        default=None,
        metavar="A,B,C,D,E",
        help="the generations of dumb, medium, ok, good and best, by hand; 'last' names the "
        "last saved generation (default: chosen from the learning progress)",
    )

    evaluate = commands.add_parser(
        "eval",
        help="measure how long the critters of some generations live, on fixed evaluation "
        "rounds, and check success criterion S1",
    )
    evaluate.add_argument("--run", type=Path, required=True, help="run directory")
    evaluate.add_argument(
        "--gens",
        type=_generation_list,
        default=[0, "last"],
        metavar="A,B,...",
        help="generations to evaluate, comma-separated, each a number or 'last'; the "
        "improvement compares the first and the last (default: 0,last)",
    )
    evaluate.add_argument(
        "--seeds",
        type=_positive_int,
        default=10,
        help="evaluation rounds per generation, the same seeds for every run (default: 10)",
    )
    evaluate.add_argument("--out", type=Path, default=None, help="also write the rows as CSV")

    plot = commands.add_parser(
        "plot",
        help="draw a run's charts for the slides: fitness, deaths and apples, as SVG and PNG",
    )
    plot.add_argument("--run", type=Path, required=True, help="run directory")
    plot.add_argument(
        "--out-dir",
        type=Path,
        default=CHARTS_DIR,
        help=f"where the charts go (default: {CHARTS_DIR})",
    )
    plot.add_argument(
        "--milestones",
        type=_generation_list,
        default=DEFAULT_MILESTONES,
        metavar="A,B,...",
        help="generations marked on every chart, comma-separated, each a number or 'last' "
        f"(default: {DEFAULT_MILESTONES}, the generations of the videos)",
    )

    diagrams = commands.add_parser(
        "diagrams",
        help="draw a run's diagrams for the slides from its best genomes: the network, the "
        "genome, a crossover and a mutation, plus the activation functions, as SVG",
    )
    diagrams.add_argument("--run", type=Path, required=True, help="run directory")
    diagrams.add_argument(
        "--out-dir",
        type=Path,
        default=DIAGRAMS_DIR,
        help=f"where the diagrams go (default: {DIAGRAMS_DIR})",
    )

    for command_parser in commands.choices.values():
        command_parser.set_defaults(command_parser=command_parser)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command in ("watch", "snapshot", "record"):
        _check_run_options(parser, args)
    config = FarmConfig()

    if args.command == "train":
        try:
            config = with_overrides(config, dict(args.overrides))
            config.check_trainable()
        except ConfigError as error:
            args.command_parser.error(f"argument --set: {error}")
        return _train(config, args)
    if args.command == "levels":
        return _levels(args)
    if args.command == "eval":
        return _eval(args)
    if args.command == "record":
        return _record(config, args)
    if args.command == "plot":
        return _plot(args)
    if args.command == "diagrams":
        return _diagrams(args)

    from farm.replay import ReplayError, until_all_dead

    try:
        replay = _replay(config, args)  # reads the run, if any, before any window opens
    except ReplayError as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    if args.until_all_dead:
        replay = until_all_dead(replay)

    from farm import app
    from farm.render.assets import MissingAssetError

    try:
        if args.command == "watch":
            app.watch(replay, scale=args.scale, brain=args.brain)
        elif args.command == "snapshot":
            app.snapshot(replay, ticks=args.ticks, out=args.out, brain=args.brain)
            print(f"wrote {args.out}")
    except MissingAssetError as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    return 0


def _check_run_options(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    milestones = getattr(args, "milestones", None) is not None
    picked = args.gen is not None or args.level is not None or args.best or milestones
    choices = ["--gen", "--level", "--best"]
    if args.command == "record":
        choices.append("--milestones")
    listed = ", ".join(choices[:-1])
    if args.run is not None and not picked:
        parser.error(f"--run needs one of the arguments {listed} or {choices[-1]}")
    if args.run is None and picked:
        parser.error(f"{listed} and {choices[-1]} need --run")
    if args.until_all_dead and args.empty:
        parser.error("--until-all-dead needs critters: use --random or --run")
    if args.command == "record":
        _check_record_options(args)
    elif args.brain and args.empty:
        parser.error("--brain needs critters: use --random or --run")


def _check_record_options(args: argparse.Namespace) -> None:
    error = args.command_parser.error
    if args.empty:
        error("--empty never ends, so there is nothing to record: use --random or --run")
    if args.milestones is not None:
        if args.out is not None:
            error("--out names one video: with --milestones, use --out-dir")
        if args.grid and len(args.milestones) != 4:
            error(f"--grid needs 4 milestones, got {len(args.milestones)}")
    else:
        if args.grid:
            error("--grid needs --milestones")
        if args.out_dir is not None:
            error("--out-dir goes with --milestones: name one video with --out")
        if args.out is None:
            error("the following arguments are required: --out")


def _replay(config: FarmConfig, args: argparse.Namespace):
    """What `watch` or `snapshot` plays. Raises `ReplayError` if the run cannot be replayed."""
    from farm import replay

    if args.empty:
        return replay.empty(config, 0 if args.seed is None else args.seed)
    if args.random:
        return replay.random_brains(config, 0 if args.seed is None else args.seed)
    run = replay.open_run(args.run)
    if args.gen is not None:
        return replay.generation(run, args.gen, args.seed)
    if args.level is not None:
        return replay.level(run, args.level, args.seed)
    return replay.best_mix(run, args.seed)


def _record(config: FarmConfig, args: argparse.Namespace) -> int:
    from farm.replay import ReplayError, until_all_dead

    try:
        from farm.record import RecordError, find_ffmpeg, record_video
        from farm.render.assets import MissingAssetError

        find_ffmpeg()
        if args.milestones is not None:
            return _record_milestones(args)
        replay = _replay(config, args)
        if args.until_all_dead:
            replay = until_all_dead(replay)
        species = _species_index(args, replay.config.critters.names)
        record_video(replay, args.out, species, brain=not args.no_brain, report=_print_now)
    except (RecordError, ReplayError, MissingAssetError) as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("farm: interrupted, no video written", file=sys.stderr)
        return 130
    return 0


def _record_milestones(args: argparse.Namespace) -> int:
    """One video per milestone generation. Every generation is checked before any video is
    written."""
    from farm import replay
    from farm.evaluation import EvaluationError, resolve_generations
    from farm.record import GRID_FILE, milestone_file, record_grid, record_video

    run = replay.open_run(args.run)
    try:
        generations = resolve_generations(run, args.milestones)
    except EvaluationError as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    species = _species_index(args, run.config.critters.names)
    replays = [replay.generation(run, g, args.seed) for g in generations]
    if args.until_all_dead:
        replays = [replay.until_all_dead(r) for r in replays]
    out_dir = args.out_dir or VIDEOS_DIR
    for generation, rep in zip(generations, replays, strict=True):
        _print_now(f"recording generation {generation}")
        out = out_dir / milestone_file(generation)
        record_video(rep, out, species, brain=not args.no_brain, report=_print_now)
    if args.grid:
        _print_now("recording the grid")
        labels = [f"Generation {g}" for g in generations]
        record_grid(replays, labels, out_dir / GRID_FILE, report=_print_now)
    return 0


def _species_index(args: argparse.Namespace, names: tuple[str, ...]) -> int:
    """The index of `--highlight` in the replay's species, 0 without it; a usage error for
    an unknown species."""
    if args.highlight is None:
        return 0
    if args.highlight not in names:
        args.command_parser.error(
            f"argument --highlight: unknown species {args.highlight!r} "
            f"(choose from {', '.join(names)})"
        )
    return names.index(args.highlight)


def _train(config: FarmConfig, args: argparse.Namespace) -> int:
    from datetime import datetime

    from farm.evolution import train
    from farm.runs import RunExistsError, run_dir_name

    run_dir = args.runs_dir / run_dir_name(args.name, datetime.now())
    try:
        summary = train(config, args.generations, args.seed, run_dir, args.name, report=_print_now)
    except RunExistsError as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    return 130 if summary.interrupted else 0


def _levels(args: argparse.Namespace) -> int:
    from farm.levels import LevelsError, choose_and_write_levels, levels_line, write_levels
    from farm.runs import NotARunError, load_run

    try:
        run = load_run(args.run)
        if args.gens is None:
            generations = choose_and_write_levels(run)
        else:
            saved = run.generations_saved
            last = saved[-1] if saved else None
            generations = tuple(last if g == "last" else g for g in args.gens)
            if None in generations:
                raise LevelsError(f"no generation is saved in {run.path}")
            write_levels(run, generations)
    except (NotARunError, LevelsError) as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    print(levels_line(generations))
    return 0


def _eval(args: argparse.Namespace) -> int:
    from farm import evaluation as ev
    from farm.runs import NotARunError, load_run

    try:
        run = load_run(args.run)
        generations = ev.resolve_generations(run, args.gens)
    except (NotARunError, ev.EvaluationError) as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    ticks_per_second = run.config.world.ticks_per_second
    for line in ev.header_lines(run, args.seeds):
        _print_now(line)
    rows = []
    for generation in generations:
        found = ev.evaluate_generation(run, generation, args.seeds)
        rows.extend(found)
        for row in found:
            _print_now(ev.row_line(row, ticks_per_second))
    for line in ev.improvement_lines(ev.improvements(rows)):
        print(line)
    if args.out is not None:
        ev.write_csv(args.out, rows)
        print(f"wrote {args.out}")
    return 0


def _plot(args: argparse.Namespace) -> int:
    from farm.charts import ChartError, write_charts
    from farm.runs import NotARunError, load_run

    try:
        written = write_charts(load_run(args.run), args.out_dir, args.milestones)
    except (NotARunError, ChartError) as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    for path in written:
        print(f"wrote {path}")
    return 0


def _diagrams(args: argparse.Namespace) -> int:
    from farm.diagrams import DiagramError, write_diagrams
    from farm.runs import NotARunError, load_run

    try:
        written = write_diagrams(load_run(args.run), args.out_dir)
    except (NotARunError, DiagramError) as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    for path in written:
        print(f"wrote {path}")
    return 0


def _print_now(line: str) -> None:
    print(line, flush=True)


def _add_mode(parser: argparse.ArgumentParser):
    """Add `--empty`, `--random`, `--run` and what to play from the run; return the group of
    `--gen`, `--level` and `--best`, so a command can add another choice to it."""
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--empty", action="store_true", help="the farm with apples only")
    mode.add_argument(
        "--random",
        action="store_true",
        help="one round of critters with random generation-0 brains drawn from the seed, "
        "and the foxes",
    )
    mode.add_argument(
        "--run",
        type=Path,
        metavar="DIR",
        help="a round from a training run, with the run's configuration: one of --gen, "
        "--level or --best",
    )
    which = parser.add_mutually_exclusive_group()
    which.add_argument(
        "--gen",
        type=_generation,
        metavar="N",
        help="with --run: replay generation N ('last' for the last saved one)",
    )
    which.add_argument(
        "--level",
        choices=LEVELS,
        help="with --run: replay one of the run's skill levels",
    )
    which.add_argument(
        "--best",
        action="store_true",
        help="with --run: the best mix, critters from every level with the best elites starred",
    )
    return which


def _add_until_all_dead(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--until-all-dead",
        action="store_true",
        help="play the round until every critter is dead: no tick cap, and no end while any "
        "critter is alive; until then the round is the same",
    )


def _add_brain(parser: argparse.ArgumentParser, help: str) -> None:
    parser.add_argument("--brain", action="store_true", help=help)


def _add_seed(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="round seed, and brain seed with --random (default: 0; with --run, the round "
        "seed saved with the generation)",
    )


def _generation(text: str) -> int | str:
    return text if text == "last" else _non_negative_int(text)


def _positive_float(text: str) -> float:
    value = float(text)
    if value <= 0:
        raise argparse.ArgumentTypeError(f"must be positive, got {text}")
    return value


def _positive_int(text: str) -> int:
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError(f"must be positive, got {text}")
    return value


def _run_name(text: str) -> str:
    from farm.runs import check_name

    try:
        return check_name(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def _level_generations(text: str) -> list[int | str]:
    """Five comma-separated generations, each a number or `last`."""
    values = [v.strip() for v in text.split(",")]
    if len(values) != 5:
        raise argparse.ArgumentTypeError(f"needs 5 generations, got {len(values)}: {text}")
    return [v if v == "last" else _non_negative_int(v) for v in values]


def _override(text: str) -> tuple[str, str]:
    """`PARAM=VALUE`, split at the first `=`."""
    param, equals, value = text.partition("=")
    if not equals or not param.strip():
        raise argparse.ArgumentTypeError(f"expected PARAM=VALUE, got {text!r}")
    return param.strip(), value


def _generation_list(text: str) -> list[int | str]:
    """Comma-separated generations, each a number or `last`."""
    return [_generation(v.strip()) for v in text.split(",")]


def _non_negative_int(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError(f"must be zero or more, got {text}")
    return value
