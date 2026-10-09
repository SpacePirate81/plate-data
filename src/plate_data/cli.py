"""Worker commands: render a work-order JSON file, then run the self-checks."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from plate_data.checks import format_results, run_checks
from plate_data.errors import PlateError
from plate_data.proof import composite_checkerboard
from plate_data.render import render


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="plate_data")
    sub = parser.add_subparsers(dest="command", required=True)

    render_parser = sub.add_parser("render", help="draw the families named in a work-order JSON file")
    render_parser.add_argument("order", type=Path)
    render_parser.add_argument("--root", type=Path, default=Path("."))

    check_parser = sub.add_parser("check", help="run the self-checks on a rendered plate")
    check_parser.add_argument("order", type=Path)
    check_parser.add_argument("--root", type=Path, default=Path("."))

    proof_parser = sub.add_parser(
        "composite",
        help="preview layer PNGs on a checkerboard (not a plate layer)",
    )
    proof_parser.add_argument("out_dir", type=Path)
    proof_parser.add_argument("--output", type=Path, required=True)
    proof_parser.add_argument("--max-width", type=int, default=0)

    args = parser.parse_args(argv)
    try:
        if args.command == "render":
            written = render(args.order, args.root)
            for path in written:
                print(f"wrote {path.relative_to(args.root).as_posix()}")
            return 0
        if args.command == "check":
            results = run_checks(args.order, args.root)
            sys.stdout.write(format_results(results))
            return 0 if all(result.ok for result in results) else 1
        composite_checkerboard(args.out_dir, args.output, args.max_width)
        print(f"wrote {args.output}")
        return 0
    except PlateError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
