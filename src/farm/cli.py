"""Command-line entry point: `farm <command>`."""

import argparse
import sys
from pathlib import Path

from farm.config import FarmConfig


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="farm", description="Farm neuroevolution POC.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    watch = commands.add_parser("watch", help="open a window and watch the farm")
    _add_mode(watch)
    _add_seed(watch)
    watch.add_argument(
        "--scale",
        type=_positive_float,
        default=None,
        help="window scale factor (default: fit the screen, at most 1.0)",
    )
    watch.epilog = "keys: g shows or hides the energy gauges; Esc quits"

    snapshot = commands.add_parser(
        "snapshot", help="write one rendered frame to a PNG file, without opening a window"
    )
    _add_mode(snapshot)
    _add_seed(snapshot)
    snapshot.add_argument(
        "--ticks",
        type=_non_negative_int,
        default=0,
        help="ticks to run before the snapshot; with --random it stops early if the round ends",
    )
    snapshot.add_argument("--out", type=Path, required=True, help="PNG file to write")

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
        "--runs-dir",
        type=Path,
        default=Path("runs"),
        help="where run directories are created (default: runs)",
    )
    train.epilog = "Ctrl+C stops the run; every finished generation stays saved"
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = FarmConfig()

    if args.command == "train":
        return _train(config, args)

    from farm import app
    from farm.render.assets import MissingAssetError

    mode = "random" if args.random else "empty"
    try:
        if args.command == "watch":
            app.watch(config, mode, seed=args.seed, scale=args.scale)
        elif args.command == "snapshot":
            app.snapshot(config, mode, seed=args.seed, ticks=args.ticks, out=args.out)
            print(f"wrote {args.out}")
    except MissingAssetError as error:
        print(f"farm: error: {error}", file=sys.stderr)
        return 1
    return 0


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


def _print_now(line: str) -> None:
    print(line, flush=True)


def _add_mode(parser: argparse.ArgumentParser) -> None:
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--empty", action="store_true", help="the farm with apples only")
    mode.add_argument(
        "--random",
        action="store_true",
        help="one round of critters with random generation-0 brains drawn from the seed, "
        "and the foxes",
    )


def _add_seed(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--seed", type=int, default=0, help="round seed, and brain seed with --random (default: 0)"
    )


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


def _non_negative_int(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError(f"must be zero or more, got {text}")
    return value
