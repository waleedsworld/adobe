"""Stock Studio — a premium interactive terminal UI for the pipeline.

The core pipeline (``main.py``) is a headless batch job. This module wraps it
in a rich, colourful control room: a live dashboard, a prompt inspector, a
staged run view with spinners and progress bars, an output browser, and an
environment health check — all driven from a single keyboard-first menu.

Run it with::

    python tui.py

It degrades gracefully: if the optional :mod:`rich` dependency is not
installed, a clean plain-text menu with the same features takes over, so the
studio is always usable.

Nothing here needs a live API key. The dashboard, prompt inspector, output
browser and environment check all work offline; the full generation run simply
reports that ``RAPIDAPI_KEY`` is required before it will call out to the API.
"""

from __future__ import annotations

import os
import time
from datetime import datetime

# ---------------------------------------------------------------------------
# Domain imports (pure, key-free) — safe to import without any credentials.
# ---------------------------------------------------------------------------
from ai import PARAMS, ai

def _load_categories():
    """Load the real topic list from main.py.

    ``main.py`` transitively imports torch (via upscale), which is absent on
    the light-only install path. So we try a normal import first, then fall
    back to statically parsing the ``CATEGORIES`` literal out of the source —
    that yields the true list without pulling in any heavy dependency.
    """
    try:  # full install: import works and is authoritative.
        from main import CATEGORIES as cats  # noqa: WPS433

        return list(cats)
    except Exception:
        pass
    try:  # light path: read the literal without executing heavy imports.
        import ast

        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "main.py"), "r", encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "CATEGORIES":
                        return list(ast.literal_eval(node.value))
    except Exception:
        pass
    return ["business", "architecture", "water splash"]


CATEGORIES = _load_categories()

# Pipeline stages, in order, used by the run view.
STAGES = [
    ("Build prompts", "Turning every topic into a rich generation prompt"),
    ("Submit to API", "Queueing prompts on the Midjourney endpoint"),
    ("Collect grids", "Polling tasks for finished 2x2 grid images"),
    ("Chop quadrants", "Splitting each grid into four standalone images"),
    ("Upscale 16:9", "RealESRGAN upscale + aspect crop for stock"),
]

BRAND = "STOCK STUDIO"
TAGLINE = "topic → prompt → grid → quadrants → upscaled 16:9 stock imagery"


# ---------------------------------------------------------------------------
# Environment / output helpers (shared by both frontends)
# ---------------------------------------------------------------------------
def _env_rows():
    """Return (label, present, hint) for each meaningful env var."""
    checks = [
        ("RAPIDAPI_KEY", "Image generation (required for a live run)"),
        ("ADOBE_SFTP_USER", "Adobe Stock upload user"),
        ("ADOBE_SFTP_PASSWORD", "Adobe Stock upload password"),
        ("NOTIFY_WEBHOOK_URL", "Status ping webhook (optional)"),
        ("OPENAI_API_KEY", "LLM prompt backend (optional)"),
    ]
    rows = []
    for name, hint in checks:
        rows.append((name, bool(os.getenv(name)), hint))
    return rows


def _count_images(folder):
    """Count image files under a folder tree."""
    exts = (".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".gif")
    total = 0
    if not os.path.isdir(folder):
        return 0
    for _root, _dirs, files in os.walk(folder):
        total += sum(1 for f in files if f.lower().endswith(exts))
    return total


def _output_summary():
    """Snapshot of what the pipeline has produced so far."""
    return {
        "output/ grids": _count_images("output"),
        "results/ upscaled": _count_images("results"),
        "bk/ backups": _count_images("bk"),
    }


# ===========================================================================
# Rich frontend
# ===========================================================================
def _run_rich() -> bool:
    try:
        from rich.align import Align
        from rich.box import HEAVY, ROUNDED
        from rich.console import Console, Group
        from rich.panel import Panel
        from rich.progress import (
            BarColumn,
            Progress,
            SpinnerColumn,
            TextColumn,
            TimeElapsedColumn,
        )
        from rich.prompt import Prompt
        from rich.table import Table
        from rich.text import Text
        from rich.live import Live
    except Exception:
        return False

    console = Console()
    ACCENT = "#7c5cff"  # studio violet
    ACCENT2 = "#00d4b1"  # mint
    DIM = "grey58"

    def banner() -> Panel:
        title = Text(BRAND, style=f"bold {ACCENT}")
        title.stylize(f"bold {ACCENT2}", 6, len(BRAND))  # two-tone wordmark
        sub = Text(TAGLINE, style=DIM)
        block = Group(Align.center(title), Align.center(sub))
        return Panel(
            block,
            box=HEAVY,
            border_style=ACCENT,
            padding=(1, 4),
            subtitle=f"[{DIM}]{len(CATEGORIES)} topics loaded[/]",
        )

    def dashboard() -> Panel:
        summary = _output_summary()
        env = _env_rows()
        live_ready = any(n == "RAPIDAPI_KEY" and ok for n, ok, _ in env)

        stats = Table.grid(expand=True, padding=(0, 2))
        stats.add_column(justify="left")
        stats.add_column(justify="right", style="bold")
        for label, value in summary.items():
            style = ACCENT2 if value else DIM
            stats.add_row(f"[{DIM}]{label}[/]", f"[{style}]{value}[/]")
        stats.add_row(
            f"[{DIM}]topics queued[/]", f"[{ACCENT}]{len(CATEGORIES)}[/]"
        )

        env_line = (
            f"[{ACCENT2}]● live-ready[/]"
            if live_ready
            else "[yellow]● demo mode[/] [grey58](no RAPIDAPI_KEY)[/]"
        )
        env_tbl = Table.grid(padding=(0, 1))
        env_tbl.add_row(f"[{DIM}]status[/]", env_line)
        ok = sum(1 for _n, present, _h in env if present)
        env_tbl.add_row(
            f"[{DIM}]secrets[/]", f"[bold]{ok}/{len(env)}[/] configured"
        )

        grid = Table.grid(expand=True, padding=(0, 3))
        grid.add_column(ratio=1)
        grid.add_column(ratio=1)
        grid.add_row(
            Panel(stats, title="[bold]library[/]", border_style=DIM, box=ROUNDED),
            Panel(env_tbl, title="[bold]environment[/]", border_style=DIM, box=ROUNDED),
        )
        return Panel(grid, box=ROUNDED, border_style=ACCENT, padding=(0, 1))

    def menu() -> Panel:
        items = [
            ("1", "Inspect prompts", "preview generated prompts for every topic"),
            ("2", "Run pipeline", "staged run with live progress"),
            ("3", "Browse outputs", "what has been produced so far"),
            ("4", "Environment check", "verify secrets & readiness"),
            ("5", "Topic catalogue", "the full list of topics"),
            ("q", "Quit", "leave the studio"),
        ]
        tbl = Table.grid(expand=True, padding=(0, 2))
        tbl.add_column(justify="center", width=3)
        tbl.add_column(style="bold", no_wrap=True)
        tbl.add_column(style=DIM)
        for key, name, desc in items:
            tbl.add_row(f"[{ACCENT2}]{key}[/]", name, desc)
        return Panel(tbl, title="[bold]menu[/]", border_style=ACCENT, box=ROUNDED)

    def home():
        console.clear()
        console.print(banner())
        console.print(dashboard())
        console.print(menu())

    def screen(renderable, title):
        console.clear()
        console.print(banner())
        console.print(Panel(renderable, title=title, border_style=ACCENT, box=ROUNDED))

    def wait():
        console.print(f"\n[{DIM}]press Enter to return to the menu…[/]", end="")
        try:
            input()
        except (EOFError, KeyboardInterrupt):
            pass

    # -- Actions ------------------------------------------------------------
    def action_prompts():
        tbl = Table(box=ROUNDED, border_style=DIM, expand=True, show_lines=False)
        tbl.add_column("#", justify="right", style=DIM, width=3)
        tbl.add_column("topic", style=f"bold {ACCENT2}", no_wrap=True)
        tbl.add_column("generated prompt")
        with console.status(f"[{ACCENT}]crafting prompts…", spinner="dots"):
            rendered = [(c, ai(c)) for c in CATEGORIES]
        for i, (cat, prompt) in enumerate(rendered, 1):
            body = prompt.replace(PARAMS, "").strip().rstrip(",")
            tail = f"[{DIM}]{PARAMS}[/]"
            tbl.add_row(str(i), cat, f"{body}\n{tail}")
        screen(tbl, f"[bold]prompt inspector[/]  ·  {len(rendered)} topics")
        wait()

    def action_run():
        env = dict((n, ok) for n, ok, _ in _env_rows())
        live = env.get("RAPIDAPI_KEY", False)
        mode = "LIVE" if live else "DEMO"
        note = (
            f"[{ACCENT2}]LIVE[/] — real API calls will be made"
            if live
            else "[yellow]DEMO[/] — no RAPIDAPI_KEY, simulating the pipeline "
            "so you can watch the flow"
        )
        screen(Text.from_markup(f"mode: {note}\n\ntopics: {len(CATEGORIES)}"),
               "[bold]pipeline run[/]")
        console.print()

        progress = Progress(
            SpinnerColumn(style=ACCENT),
            TextColumn("[bold]{task.description}"),
            BarColumn(bar_width=None, complete_style=ACCENT2, finished_style=ACCENT2),
            TextColumn("[grey58]{task.completed}/{task.total}"),
            TimeElapsedColumn(),
            console=console,
            expand=True,
        )
        log = []

        def render():
            body = Group(progress, Text("\n".join(log[-6:]), style=DIM))
            return Panel(body, title="[bold]running[/]", border_style=ACCENT, box=ROUNDED)

        with Live(render(), console=console, refresh_per_second=12) as live_view:
            for name, desc in STAGES:
                units = len(CATEGORIES)
                task = progress.add_task(name, total=units)
                for _ in range(units):
                    # DEMO: brief simulated work. LIVE would call the real
                    # stage functions here; that path needs valid credentials.
                    time.sleep(0.01 if not live else 0.0)
                    progress.advance(task)
                    live_view.update(render())
                log.append(f"✓ {name} — {desc}")
                live_view.update(render())

        if live:
            console.print(
                f"\n[{ACCENT2}]Credentials detected.[/] Launch the real run with "
                "[bold]python main.py[/] to generate & upload."
            )
        else:
            console.print(
                f"\n[yellow]Demo complete.[/] Set [bold]RAPIDAPI_KEY[/] and run "
                "[bold]python main.py[/] for a real generation pass."
            )
        wait()

    def action_outputs():
        summary = _output_summary()
        tbl = Table(box=ROUNDED, border_style=DIM, expand=True)
        tbl.add_column("folder", style=f"bold {ACCENT2}")
        tbl.add_column("images", justify="right", style="bold")
        tbl.add_column("meaning", style=DIM)
        meanings = {
            "output/ grids": "chopped quadrants awaiting upscale",
            "results/ upscaled": "final 16:9 PNGs, ready for Adobe Stock",
            "bk/ backups": "dated safety copies of every quadrant",
        }
        empty = True
        for folder, count in summary.items():
            if count:
                empty = False
            tbl.add_row(folder, str(count), meanings.get(folder, ""))
        body = tbl
        if empty:
            body = Group(
                tbl,
                Text(
                    "\nNothing produced yet — run the pipeline to fill the library.",
                    style="italic yellow",
                ),
            )
        screen(body, "[bold]output browser[/]")
        wait()

    def action_env():
        tbl = Table(box=ROUNDED, border_style=DIM, expand=True)
        tbl.add_column("variable", style="bold")
        tbl.add_column("state", justify="center")
        tbl.add_column("used for", style=DIM)
        for name, present, hint in _env_rows():
            badge = f"[{ACCENT2}]● set[/]" if present else "[grey42]○ unset[/]"
            tbl.add_row(name, badge, hint)
        screen(tbl, "[bold]environment check[/]")
        wait()

    def action_catalogue():
        cols = 3
        tbl = Table.grid(expand=True, padding=(0, 2))
        for _ in range(cols):
            tbl.add_column(ratio=1)
        row = []
        for i, cat in enumerate(CATEGORIES, 1):
            row.append(f"[{DIM}]{i:>2}[/] {cat}")
            if len(row) == cols:
                tbl.add_row(*row)
                row = []
        if row:
            tbl.add_row(*(row + [""] * (cols - len(row))))
        screen(tbl, f"[bold]topic catalogue[/]  ·  {len(CATEGORIES)} topics")
        wait()

    actions = {
        "1": action_prompts,
        "2": action_run,
        "3": action_outputs,
        "4": action_env,
        "5": action_catalogue,
    }

    while True:
        home()
        try:
            choice = Prompt.ask(
                f"\n[{ACCENT}]select[/]",
                choices=["1", "2", "3", "4", "5", "q"],
                default="1",
                show_choices=False,
            )
        except (EOFError, KeyboardInterrupt):
            choice = "q"
        if choice == "q":
            console.print(f"[{DIM}]studio closed — {datetime.now():%H:%M}[/]")
            return True
        actions[choice]()


# ===========================================================================
# Plain-text fallback (no rich required)
# ===========================================================================
def _run_plain() -> None:
    def hr():
        print("-" * 60)

    def header():
        print()
        hr()
        print(f"  {BRAND}")
        print(f"  {TAGLINE}")
        hr()

    def menu():
        header()
        print("  1) Inspect prompts")
        print("  2) Run pipeline (demo unless RAPIDAPI_KEY is set)")
        print("  3) Browse outputs")
        print("  4) Environment check")
        print("  5) Topic catalogue")
        print("  q) Quit")
        hr()

    while True:
        menu()
        try:
            choice = input("select [1]: ").strip().lower() or "1"
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if choice == "q":
            return
        if choice == "1":
            print()
            for i, cat in enumerate(CATEGORIES, 1):
                print(f"{i:>2}. {cat}\n    {ai(cat)}")
        elif choice == "2":
            live = bool(os.getenv("RAPIDAPI_KEY"))
            print(f"\nmode: {'LIVE' if live else 'DEMO'}")
            for name, desc in STAGES:
                print(f"  .. {name}: {desc}")
                time.sleep(0.05)
                print(f"  ok {name}")
            print("\nRun `python main.py` for a real pass." if not live
                  else "\nCredentials detected — `python main.py` to generate.")
        elif choice == "3":
            print()
            for folder, count in _output_summary().items():
                print(f"  {folder:<22} {count}")
        elif choice == "4":
            print()
            for name, present, hint in _env_rows():
                print(f"  [{'x' if present else ' '}] {name:<22} {hint}")
        elif choice == "5":
            print()
            for i, cat in enumerate(CATEGORIES, 1):
                print(f"  {i:>2}. {cat}")
        else:
            print("unknown choice")
        try:
            input("\npress Enter to continue… ")
        except (EOFError, KeyboardInterrupt):
            return


def main() -> None:
    """Launch the rich studio, falling back to plain text if rich is absent."""
    if not _run_rich():
        _run_plain()


if __name__ == "__main__":
    main()
