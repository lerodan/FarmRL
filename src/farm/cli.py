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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = FarmConfig()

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


def _non_negative_int(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError(f"must be zero or more, got {text}")
    return value
