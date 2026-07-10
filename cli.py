"""Command-line interface for Stock Studio.

A thin, dependency-light wrapper over the pipeline modules so the tool is
usable as a real command once installed:

    pip install .            # exposes the ``stock-studio`` command
    stock-studio prompt "water splash"
    stock-studio demo
    stock-studio run

Every subcommand maps onto a function that already lives in the codebase, so
this file adds a friendly front door without changing any pipeline behaviour.
"""

from __future__ import annotations

import argparse
import sys

__version__ = "1.0.0"

_DEMO_TOPICS = ["architecture", "water splash", "AI chatbot"]


def _cmd_prompt(args: argparse.Namespace) -> int:
    """Print a generation-ready prompt for each topic (no API calls)."""
    from ai import ai

    for topic in args.topics:
        print(ai(topic, args.variant))
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    """Run the preflight environment check."""
    from doctor import run as doctor_run

    return doctor_run(args.extras)


def _cmd_metadata(args: argparse.Namespace) -> int:
    """Generate Adobe Stock titles/keywords/CSV/XMP for topics or a folder."""
    from metadata import main as metadata_main

    return metadata_main(args.extras)


def _cmd_tui(_args: argparse.Namespace) -> int:
    """Launch the interactive Stock Studio control room (needs `rich`)."""
    from tui import main as tui_main

    tui_main()
    return 0


def _cmd_demo(_args: argparse.Namespace) -> int:
    """Show what the offline prompt engine produces, with zero live keys."""
    from ai import ai

    print("Stock Studio — offline prompt-engine demo\n")
    for topic in _DEMO_TOPICS:
        print(f"{topic!r:>20} -> {ai(topic)}")
    print(
        "\nThese prompts feed the generation step. Set RAPIDAPI_KEY and run "
        "`stock-studio run` to generate real imagery."
    )
    return 0


def _cmd_run(_args: argparse.Namespace) -> int:
    """Run the full generate -> slice -> upscale pipeline."""
    from main import run

    run()
    return 0


def _cmd_upload(_args: argparse.Namespace) -> int:
    """Push finished PNGs in results/ to the Adobe Stock contributor SFTP."""
    from upload import upload_results

    upload_results()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stock-studio",
        description=(
            "AI stock-image assembly line: topics in, upscaled 16:9 PNGs out."
        ),
    )
    parser.add_argument(
        "-V", "--version", action="version", version=f"stock-studio {__version__}"
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    p_prompt = sub.add_parser(
        "prompt", help="build a Midjourney prompt for one or more topics"
    )
    p_prompt.add_argument("topics", nargs="+", help="topic(s) to turn into prompts")
    p_prompt.add_argument(
        "-V2", "--variant", choices=["a", "b"], default=None,
        help="prompt variant: 'a' cinematic photoreal (default), 'b' editorial minimal",
    )
    p_prompt.set_defaults(func=_cmd_prompt)

    p_demo = sub.add_parser(
        "demo", help="show sample prompts offline (no API keys needed)"
    )
    p_demo.set_defaults(func=_cmd_demo)

    p_run = sub.add_parser("run", help="run the full pipeline (needs RAPIDAPI_KEY)")
    p_run.set_defaults(func=_cmd_run)

    p_upload = sub.add_parser(
        "upload", help="upload results/ to Adobe Stock over SFTP"
    )
    p_upload.set_defaults(func=_cmd_upload)

    p_doctor = sub.add_parser(
        "doctor", help="preflight check: keys, deps, writable dirs"
    )
    p_doctor.set_defaults(func=_cmd_doctor)

    p_meta = sub.add_parser(
        "metadata", help="Adobe Stock titles/keywords/CSV/XMP for topics or a folder"
    )
    p_meta.set_defaults(func=_cmd_metadata)

    p_tui = sub.add_parser(
        "tui", help="launch the interactive control room (needs `rich`)"
    )
    p_tui.set_defaults(func=_cmd_tui)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args, extras = parser.parse_known_args(argv)
    args.extras = extras
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    # Only doctor/metadata forward extra args; anything else is a real typo.
    if extras and args.func not in (_cmd_doctor, _cmd_metadata):
        parser.error("unrecognized arguments: " + " ".join(extras))
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
